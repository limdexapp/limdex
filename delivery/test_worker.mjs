import assert from "node:assert/strict";
import { createHash, randomBytes } from "node:crypto";
import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import test from "node:test";
import { delivery } from "./worker.mjs";

const schema = readFileSync(new URL("./schema.sql", import.meta.url), "utf8");
const cookieName = "__Host-limdex-review";
const hash = value => createHash("sha256").update(value).digest("hex");
const origin = "https://downloads.example.test";
const path = "/windows/market-x64";
const start = 1800000000;

// Run the actual schema and receipt statements with an ephemeral SQLite database.
function setup(t) {
  const db = new DatabaseSync(":memory:");
  t.after(() => db.close());
  db.exec(schema);
  const rows = () => db.prepare("SELECT * FROM windows_receipts ORDER BY accepted_at").all();
  let time = start;
  t.mock.method(Date, "now", () => time * 1000);
  const outbound = t.mock.method(globalThis, "fetch", async () => { throw new Error("offline"); });
  t.after(() => assert.equal(outbound.mock.callCount(), 0));
  const objects = new Map();
  const builds = {};
  for (const app of ["market", "trades"]) {
    for (const arch of ["x64", "x86"]) {
      const key = app + "-" + arch;
      const filename = (app === "market" ? "rolimons-app" : "trade-bot-ecosystem") + "-windows-" + arch + ".zip";
      const packet = "notices for " + key;
      const conditions = "Windows conditions <sample> & terms";
      objects.set(hash(key) + ".zip", key);
      objects.set(hash(packet) + ".zip", packet);
      builds[key] = {
        product: "Limdex " + app, arch, version: "1.2.3", filename, commit: hash(app).slice(0, 40),
        sha256: hash(key), size: key.length, noticesSha256: hash(packet), noticesSize: packet.length,
        siteTermsSha256: hash("Limdex terms"), conditions, conditionsSha256: hash(conditions), agreement: "Sample terms", statement: "I agree for " + key,
      };
    }
  }
  const worker = delivery({ schema: 1, builds });
  const env = {
    SITE_ORIGIN: origin, ENABLED: "true", RECEIPT_SECRET: randomBytes(32).toString("hex"),
    WINDOWS_LIMIT: { limit: async () => ({ success: true }) },
    PACKAGES: {
      head: async name => objects.has(name) ? { size: objects.get(name).length } : null,
      async get(name) {
        const data = objects.get(name);
        if (!data) return null;
        const sha256 = Uint8Array.from(Buffer.from(hash(data), "hex")).buffer;
        return { size: data.length, checksums: { sha256 }, body: new Response(data).body };
      },
    },
    RECEIPTS: {
      prepare: sql => ({
        bind: (...args) => ({
          first: async () => db.prepare(sql).get(...args) ?? null,
          run: async () => ({ success: true, meta: db.prepare(sql).run(...args) }),
        }),
      }),
    },
    ASSETS: { fetch: async req => new URL(req.url).pathname === "/docs-terms"
      ? new Response("Limdex terms", { headers: { "Content-Type": "text/html" } })
      : new Response("static site") },
  };
  // Simulate a browser returning the first-party cookie on subsequent requests.
  let cookie;
  function request(url = path, { headers, ...init } = {}) {
    const defaults = { "CF-Connecting-IP": "192.0.2.10" };
    if (cookie) defaults.Cookie = cookie;
    return worker.fetch(new Request(new URL(url, origin), { ...init, headers: { ...defaults, ...headers } }), env);
  }
  async function review(url = path) {
    const response = await request(url);
    assert.equal(response.status, 200);
    const issued = response.headers.get("set-cookie");
    if (issued) cookie = issued.split(";")[0];
    assert.ok(cookie);
    const html = await response.text();
    const challenge = html.match(/name="request" value="([^"]+)"/)?.[1];
    assert.ok(challenge);
    return challenge;
  }
  function submit(challenge, { url = path, headers, ...options } = {}) {
    return request(url, { method: "POST", body: "request=" + challenge + "&accept=yes", ...options,
      headers: { Origin: origin, "Content-Type": "application/x-www-form-urlencoded",
        "Sec-Fetch-Site": "same-origin", ...headers } });
  }
  return { worker, env, rows, objects, build: builds["market-x64"], request, review, submit,
    browserCookie: () => cookie, advance: seconds => { time += seconds; } };
}

async function denied(response, status) {
  assert.equal(response.status, status);
  assert.match(response.headers.get("cache-control"), /no-store/);
  assert.match(response.headers.get("content-type"), /^text\/html/);
  assert.equal(response.headers.get("content-disposition"), null);
  assert.doesNotMatch(await response.text(), /name="request"|@example\.test|database error/);
}

// Force both preflight reads to finish before either INSERT so the race is deterministic.
async function race(env, submit, first, second) {
  const db = env.RECEIPTS;
  const gate = Promise.withResolvers();
  let reads = 0;
  env.RECEIPTS = {
    prepare: sql => ({
      bind(...args) {
        const statement = db.prepare(sql).bind(...args);
        return { ...statement, async first() {
          const result = await statement.first();
          if (++reads === 2) gate.resolve();
          await gate.promise;
          return result;
        } };
      },
    }),
  };
  try {
    const results = await Promise.all([submit(first), submit(second)]);
    assert.deepEqual(results.map(response => response.status).sort(), [200, 409]);
    return results.find(response => response.ok);
  } finally {
    env.RECEIPTS = db;
  }
}

test("activating downloads discards validators for a cached static-only page", async t => {
  const { env, request } = setup(t);
  const headers = { "If-None-Match": '"source"', "If-Modified-Since": "Tue, 01 Jan 2030 12:00:00 GMT",
    Range: "bytes=0-50", "If-Range": '"source"' };
  let forwarded;
  env.ASSETS.fetch = async req => {
    forwarded = req.headers;
    return new Response("fallback", { status: 404 });
  };
  await request("/downloads", { headers });
  for (const name in headers) assert.equal(forwarded.get(name), null);
  await request("/index.html", { headers });
  assert.equal(forwarded.get("If-None-Match"), '"source"');
});

test("disabled or incomplete configuration serves the static site and hides protected routes", async t => {
  const { request, env } = setup(t);
  for (const name of ["ENABLED", "RECEIPT_SECRET", "WINDOWS_LIMIT", "PACKAGES", "RECEIPTS"]) {
    const saved = env[name];
    delete env[name];
    assert.equal(await (await request("/downloads.html")).text(), "static site");
    await denied(await request(path), 404);
    env[name] = saved;
  }
});

test("protected URLs reject direct file links, other origins and unsupported methods", async t => {
  const { request, rows, build } = setup(t);
  for (const target of [path, path + "/notices"]) {
    await denied(await request(target, { method: "HEAD" }), 405);
  }
  for (const url of [path + "?download=1", path + ".zip", "/windows/" + build.sha256 + ".zip",
    "https://other.example.test" + path, origin.replace("https:", "http:") + path]) {
    await denied(await request(url), 404);
  }
  await denied(await request(path + "/notices", { method: "POST" }), 405);
  assert.equal(rows().length, 0);
});

test("anonymous visitors can review the terms and notices before agreement without receiving app bytes", async t => {
  const { request, rows, build } = setup(t);
  const response = await request(path, { headers: { Range: "bytes=0-20" } });
  assert.equal(response.status, 200);
  assert.match(response.headers.get("cache-control"), /no-store/);
  assert.match(response.headers.get("content-security-policy"), /frame-ancestors 'none'/);
  assert.match(response.headers.get("content-security-policy"), /form-action 'self'/);
  const html = await response.text();
  assert.ok(html.includes(build.sha256) && html.includes(build.statement));
  assert.ok(html.includes("Verify this ZIP") && html.includes("Agree and download"));
  assert.ok(html.includes("&lt;sample&gt; &amp; terms"));
  assert.ok(html.includes('href="/docs-terms.html"') && html.includes("Ages 13+"));
  assert.ok(html.includes("13–17") && html.includes("parent or guardian"));
  assert.ok(html.includes("Adurite requires age 18 or older."));
  assert.doesNotMatch(await (await request("/windows/trades-x64")).text(), /Adurite/);
  assert.ok(html.includes('href="/docs-privacy-policy.html#part-2"'));
  assert.match(html, /<input [^>]*type="checkbox"[^>]*required/);
  assert.doesNotMatch(html, /\bchecked\b|\bemail\b|sign[ -]?in|account ID/i);
  const [pair, ...flags] = response.headers.get("set-cookie").split(/;\s*/);
  assert.match(pair, /^__Host-limdex-review=[0-9a-f]{32}$/);
  assert.deepEqual(flags.map(flag => flag.toLowerCase()).sort(),
    ["httponly", "max-age=900", "path=/", "samesite=strict", "secure"]);
  assert.ok(!html.includes(pair.split("=")[1]));
  const notices = await request(path + "/notices");
  assert.equal(notices.status, 200);
  assert.equal(notices.headers.get("set-cookie"), null);
  assert.equal(hash(await notices.bytes()), build.noticesSha256);
  assert.equal(rows().length, 0);
});

test("missing or corrupt site terms digest blocks delivery", async t => {
  const { request, submit, review, rows, build } = setup(t);
  const id = await review();
  for (const value of [undefined, "", "x".repeat(64)]) {
    build.siteTermsSha256 = value;
    await denied(await request(path), 503);
    await denied(await submit(id), 503);
  }
  assert.equal(rows().length, 0);
});

test("a stale or missing terms page stops review and delivery even with an unchanged manifest", async t => {
  const { request, env, review, submit, rows } = setup(t);
  const id = await review();
  for (const status of [200, 404]) {
    env.ASSETS.fetch = async req => {
      assert.equal(req.url, origin + "/docs-terms");
      assert.equal(req.headers.has("cookie"), false);
      return new Response("different terms", { status, headers: { "Content-Type": "text/html" } });
    };
    await denied(await request(path), 503);
    await denied(await submit(id), 503);
  }
  assert.equal(rows().length, 0);
});

test("an interrupted transfer requires a new review and keeps the original receipt", async t => {
  const { review, submit, rows, build } = setup(t);
  const id = await review();
  const response = await submit(id);
  assert.equal(response.status, 200);
  await response.body.cancel();
  await denied(await submit(id), 409);
  assert.equal(rows().length, 1);
  const retry = await submit(await review());
  assert.equal(hash(await retry.bytes()), build.sha256);
  assert.equal(rows().length, 2);
});

test("only an explicit, bounded, same-origin form can grant access", async t => {
  const { submit, review, rows } = setup(t);
  const id = await review();
  for (const headers of [{ Origin: "null" }, { Origin: "https://other.example.test" },
    { "Sec-Fetch-Site": "cross-site" }, { "Content-Type": "text/plain" }, { "Content-Encoding": "gzip" },
    { "Content-Length": "513" }]) await denied(await submit(id, { headers }), 403);
  for (const suffix of ["", "&accept=no", "&accept=yes&accept=yes", "&accept=yes&request=" + id,
    "&accept=yes" + "&".repeat(513)]) {
    await denied(await submit(id, { body: "request=" + id + suffix }), 403);
  }
  await denied(await submit(id.replace(/^./, char => char === "0" ? "1" : "0")), 403);
  assert.equal(rows().length, 0);
});

test("each form requires its original browser cookie, even alongside unrelated cookies", async t => {
  const { review, submit, request, rows, browserCookie } = setup(t);
  const fresh = await request();
  const other = fresh.headers.get("set-cookie").split(";")[0];
  const id = await review();
  const cookie = browserCookie();
  assert.notEqual(cookie, other);
  for (const Cookie of [other, cookie + "; " + cookie, cookie + "; " + other, other + "; " + cookie,
    "other=" + cookie, cookie + "bad", cookieName + "=", cookieName + "=invalid"]) {
    await denied(await submit(id, { headers: { Cookie } }), 403);
  }
  assert.equal(rows().length, 0);
  assert.equal((await submit(id, { headers: { Cookie: "theme=light; " + cookie + "; test=yes" } })).status, 200);
});

test("a POST without a cookie cannot use a valid challenge", async t => {
  const { request, submit, rows } = setup(t);
  const html = await (await request()).text();
  const id = html.match(/name="request" value="([^"]+)"/)[1];
  await denied(await submit(id), 403);
  assert.equal(rows().length, 0);
});

test("opening two tabs preserves the browser cookie and gives each review a different grant", async t => {
  const { review, submit, browserCookie, rows } = setup(t);
  const first = await review();
  const cookie = browserCookie();
  const url = "/windows/trades-x86";
  const second = await review(url);
  assert.notEqual(first, second);
  assert.equal(browserCookie(), cookie);
  assert.equal((await submit(first)).status, 200);
  assert.equal((await submit(second, { url })).status, 200);
  assert.equal(rows().length, 2);
});

test("a review belongs to one app, architecture, package, source revision and set of terms", async t => {
  const { review, submit, rows, build } = setup(t);
  const id = await review();
  await denied(await submit(id, { url: "/windows/market-x86" }), 403);
  await denied(await submit(id, { url: "/windows/trades-x64" }), 403);
  for (const field of ["commit", "version", "agreement", "statement", "conditions", "sha256", "noticesSha256", "siteTermsSha256"]) {
    const value = build[field];
    build[field] = field.toLowerCase().endsWith("sha256") ? hash("replacement") : value + " changed";
    await denied(await submit(id), 403);
    build[field] = value;
  }
  assert.equal(rows().length, 0);
});

test("a review expires after 15 minutes even if the browser keeps the cookie", async t => {
  const { review, submit, advance, rows } = setup(t);
  const id = await review();
  advance(900);
  await denied(await submit(id), 403);
  assert.equal(rows().length, 0);
});

test("parallel submissions and retries produce one attachment and one receipt without any visitor or browser identifier", async t => {
  const { review, submit, rows, env, build } = setup(t);
  const id = await review();
  const result = await race(env, submit, id, id);
  assert.equal(result.headers.get("content-type"), "application/zip");
  assert.equal(result.headers.get("content-disposition"), 'attachment; filename="' + build.filename + '"');
  assert.match(result.headers.get("cache-control"), /no-store/);
  assert.equal(hash(await result.bytes()), build.sha256);
  const get = t.mock.method(env.PACKAGES, "get");
  await denied(await submit(id), 409);
  assert.equal(get.mock.callCount(), 0);
  assert.equal(rows().length, 1);
  assert.deepEqual({ ...rows()[0] }, {
    request_id: id.split(".")[0], accepted_at: start,
    build: "market-x64", version: build.version, source_commit: build.commit, filename: build.filename,
    package_sha256: build.sha256, notices_sha256: build.noticesSha256, conditions_sha256: build.conditionsSha256,
    agreement_sha256: hash(JSON.stringify([build.agreement, build.conditions, build.statement, build.siteTermsSha256])), statement: build.statement,
  });
});

test("missing or substituted documents and binaries cannot yield a receipt or a download", async t => {
  const { request, review, submit, rows, build, objects } = setup(t);
  const id = await review();
  const packet = build.noticesSha256 + ".zip";
  const file = build.sha256 + ".zip";
  const notices = objects.get(packet);
  objects.set(packet, "x".repeat(build.noticesSize));
  await denied(await request(path), 503);
  await denied(await request(path + "/notices"), 503);
  await denied(await submit(id), 503);
  objects.delete(packet);
  await denied(await request(path), 503);
  await denied(await submit(id), 503);
  objects.set(packet, notices);
  for (const size of [build.size, build.size + 1]) {
    objects.set(file, "x".repeat(size));
    await denied(await submit(id), 503);
  }
  objects.delete(file);
  await denied(await request(path), 503);
  await denied(await submit(id), 503);
  assert.equal(rows().length, 0);
});

test("database errors fail closed and allow a retry after recovery", async t => {
  const { review, submit, rows, env } = setup(t);
  const id = await review();
  const db = env.RECEIPTS;
  env.RECEIPTS = { prepare() { throw new Error("database error"); } };
  await denied(await submit(id), 503);
  env.RECEIPTS = {
    prepare(sql) {
      if (/INSERT INTO/i.test(sql)) throw new Error("database error");
      return db.prepare(sql);
    },
  };
  await denied(await submit(id), 503);
  assert.equal(rows().length, 0);
  env.RECEIPTS = db;
  assert.equal((await submit(id)).status, 200);
  assert.equal(rows().length, 1);
});

test("rate limits block reviews, notices and form posts before any package reads", async t => {
  const { request, review, submit, env, rows } = setup(t);
  const id = await review();
  const get = t.mock.method(env.PACKAGES, "get");
  const head = t.mock.method(env.PACKAGES, "head");
  const limit = t.mock.method(env.WINDOWS_LIMIT, "limit", async () => ({ success: false }));
  for (const response of [await request(), await request(path + "/notices"), await submit(id)]) {
    await denied(response, 429);
    assert.equal(response.headers.get("retry-after"), "60");
  }
  assert.equal(limit.mock.callCount(), 3);
  for (const call of limit.mock.calls) assert.ok(call.arguments[0].key);
  assert.equal(get.mock.callCount(), 0);
  assert.equal(head.mock.callCount(), 0);
  assert.equal(rows().length, 0);
  limit.mock.restore();
  assert.equal((await submit(id)).status, 200);
});

test("the edge limit uses a rotating key independent of browser cookies and forwarded headers", async t => {
  const { env, review, request, submit, advance } = setup(t);
  const limit = t.mock.method(env.WINDOWS_LIMIT, "limit");
  const id = await review();
  await request(path + "/notices", { headers: { "X-Forwarded-For": "192.0.2.99" } });
  await request(path, { headers: { "CF-Connecting-IP": "192.0.2.11" } });
  assert.equal((await submit(id)).status, 200);
  advance(3600);
  await review();

  const keys = limit.mock.calls.map(call => call.arguments[0].key);
  assert.equal(keys.length, 5);
  for (const key of keys) assert.match(key, /^[0-9a-f]{64}$/);
  assert.equal(keys[0], keys[1]);
  assert.notEqual(keys[0], keys[2]);
  assert.notEqual(keys[0], keys[3]);
  assert.notEqual(keys[0], keys[4]);
});

test("an unavailable rate limiter fails closed", async t => {
  const { review, submit, env, rows } = setup(t);
  const id = await review();
  env.WINDOWS_LIMIT.limit = async () => { throw new Error("offline"); };
  await denied(await submit(id), 503);
  assert.equal(rows().length, 0);
});

test("rotating the receipt secret invalidates outstanding reviews", async t => {
  const { review, submit, env, rows } = setup(t);
  const id = await review();
  env.RECEIPT_SECRET = randomBytes(32).toString("hex");
  await denied(await submit(id), 403);
  assert.equal(rows().length, 0);
  assert.equal((await submit(await review())).status, 200);
});

test("the daily cleanup removes expired receipts while keeping newer ones", async t => {
  const { review, submit, rows, advance, worker, env } = setup(t);
  await submit(await review());
  advance(86400);
  await submit(await review());
  advance(364 * 86400 + 1);
  assert.equal(rows().length, 2);
  await worker.scheduled({}, env);
  assert.deepEqual(rows().map(row => row.accepted_at), [start + 86400]);
});

test("download adapter keeps both architectures and the unsigned version without extra actions", async t => {
  const { env, request } = setup(t);
  const handlers = new Map();
  env.ASSETS.fetch = async () => new Response("static site", {headers: {"Content-Type": "text/html"}});
  globalThis.HTMLRewriter = class {
    on(selector, handler) { handlers.set(selector, handler); return this; }
    transform(response) { return response; }
  };
  t.after(() => { delete globalThis.HTMLRewriter; });
  await request("/downloads.html?arch=x86");
  for (const [app, tab] of [["market", "rolimons"], ["trades", "trade-bot"]]) {
    const selector = [...handlers.keys()].find(key => key.startsWith("#" + tab + "[") && key.endsWith(" [data-build]"));
    assert.ok(selector.includes("data-windows-revision="));
    const attrs = {"data-build": "", href: "#build-" + tab};
    let inserted = "", label = "";
    const link = {
      removeAttribute(name) { delete attrs[name]; return this; },
      setAttribute(name, value) { attrs[name] = value; return this; },
      setInnerContent(value) { label = value; return this; },
      after(value) { inserted = value; return this; },
    };
    handlers.get(selector).element(link);
    assert.equal(attrs["data-build"], undefined);
    assert.equal(attrs["data-package"], app);
    assert.equal(attrs.href, "/windows/" + app + "-x86");
    assert.equal(label, "Download for Windows");
    assert.ok(!inserted.includes("data-build"));
    assert.ok(inserted.startsWith('<noscript'));
    handlers.get(selector.replace("[data-build]", "[data-release-info]")).element(link);
    assert.match(label, /^v[0-9.]+ · Unsigned$/);
    assert.ok(inserted.includes('/windows/' + app + '-x64'));
    assert.ok(inserted.includes('/windows/' + app + '-x86'));
  }
});

test("setup and ZIP reviews cannot be exchanged and receipts identify the exact installer", async t => {
  const { request, review, submit, rows, build, objects } = setup(t);
  const url = path + "/setup";
  await denied(await request(url), 503);
  const data = "installer";
  build.setup = { filename: "limdex-market-x64-setup.exe", size: data.length, sha256: hash(data), archive: build.sha256 };
  objects.set(hash(data) + ".exe", data);
  const zip = await review();
  const token = await review(url);
  await denied(await submit(zip, { url }), 403);
  await denied(await submit(token), 403);
  assert.equal(rows().length, 0);
  const response = await submit(token, { url });
  assert.equal(response.headers.get("content-type"), "application/octet-stream");
  assert.equal(response.headers.get("content-disposition"), 'attachment; filename="' + build.setup.filename + '"');
  assert.equal(await response.text(), data);
  assert.equal(rows()[0].package_sha256, hash(data));
  assert.equal(rows()[0].filename, build.setup.filename);
  await denied(await submit(token, { url }), 409);
  build.setup.archive = hash("wrong");
  await denied(await request(url), 503);
  assert.equal((await submit(zip)).status, 200);
});

test("MSI setup delivery verifies format, MIME type, receipt, replay denial and archive binding", async t => {
  const { request, review, submit, rows, build, objects } = setup(t);
  const url = path + "/setup";
  const data = "msi-installer";
  build.setup = { filename: "limdex-market-x64-setup.msi", size: data.length, sha256: hash(data), archive: build.sha256 };
  objects.set(hash(data) + ".msi", data);
  const page = await request(url);
  assert.equal(page.status, 200);
  const html = await page.text();
  assert.ok(html.includes("MSI Installer") && html.includes("Verify this installer"));
  const cookie = page.headers.get("set-cookie").split(";")[0];
  const token = html.match(/name="request" value="([^"]+)"/)[1];
  const response = await submit(token, { url, headers: { Cookie: cookie } });
  assert.equal(response.status, 200);
  assert.equal(response.headers.get("content-type"), "application/x-msi");
  assert.equal(response.headers.get("content-disposition"), 'attachment; filename="limdex-market-x64-setup.msi"');
  assert.equal(await response.text(), data);
  assert.equal(rows()[0].package_sha256, hash(data));
  assert.equal(rows()[0].filename, "limdex-market-x64-setup.msi");
  await denied(await submit(token, { url, headers: { Cookie: cookie } }), 409);
  build.setup.archive = hash("wrong");
  await denied(await request(url), 503);
  assert.equal((await submit(await review())).status, 200);
});
