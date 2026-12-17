import assert from "node:assert/strict";
import { createHash, generateKeyPairSync, randomBytes, sign } from "node:crypto";
import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import test from "node:test";
import { delivery } from "./worker.mjs";

const schema = readFileSync(new URL("./schema.sql", import.meta.url), "utf8");
const { publicKey, privateKey } = generateKeyPairSync("rsa", { modulusLength: 2048 });
const jwk = { ...publicKey.export({ format: "jwk" }), kid: "local", alg: "RS256", use: "sig" };
const encode = obj => Buffer.from(JSON.stringify(obj)).toString("base64url");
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
  t.mock.method(globalThis, "fetch", async () => Response.json({ keys: [jwk] }));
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
        conditions, conditionsSha256: hash(conditions), agreement: "Sample terms", statement: "I agree for " + key,
      };
    }
  }
  const worker = delivery({ schema: 1, builds });
  const env = {
    SITE_ORIGIN: origin, ENABLED: "true", RECEIPT_SECRET: randomBytes(32).toString("hex"),
    ACCESS_ISSUER: "https://example.cloudflareaccess.com", ACCESS_AUD: "windows",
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
    ASSETS: { fetch: async () => new Response("static site") },
  };
  function token(sub) {
    const claims = { iss: env.ACCESS_ISSUER, aud: [env.ACCESS_AUD], sub, type: "app",
      email: sub + "@example.test", iat: time - 1, nbf: time - 1, exp: time + 3600 };
    const data = encode({ typ: "JWT", kid: jwk.kid, alg: jwk.alg }) + "." + encode(claims);
    return data + "." + sign("sha256", Buffer.from(data), privateKey).toString("base64url");
  }
  function request(url = path, { user = "alice", headers, ...init } = {}) {
    const identity = user ? { "Cf-Access-Jwt-Assertion": token(user) } : {};
    return worker.fetch(new Request(new URL(url, origin), { ...init, headers: { ...identity, ...headers } }), env);
  }
  async function review(url = path, user) {
    const response = await request(url, { user });
    assert.equal(response.status, 200);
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
    advance: seconds => { time += seconds; } };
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
  for (const name of ["ENABLED", "RECEIPT_SECRET", "ACCESS_AUD", "ACCESS_ISSUER", "PACKAGES", "RECEIPTS"]) {
    const saved = env[name];
    delete env[name];
    assert.equal(await (await request("/downloads.html", { user: null })).text(), "static site");
    await denied(await request(path, { user: null }), 404);
    env[name] = saved;
  }
});

test("protected URLs reject unsigned identities, direct file links, other origins and unsupported methods", async t => {
  const { request, rows, build } = setup(t);
  for (const target of [path, path + "/notices"]) {
    await denied(await request(target, { user: null }), 403);
    await denied(await request(target, { method: "HEAD" }), 405);
  }
  for (const url of [path + "?download=1", path + ".zip", "/windows/" + build.sha256 + ".zip",
    "https://other.example.test" + path, origin.replace("https:", "http:") + path]) {
    await denied(await request(url), 404);
  }
  await denied(await request(path + "/notices", { method: "POST" }), 405);
  assert.equal(rows().length, 0);
});

test("review and notices are accessible before any acceptance without releasing app bytes", async t => {
  const { request, rows, build } = setup(t);
  const response = await request(path, { headers: { Range: "bytes=0-20" } });
  assert.equal(response.status, 200);
  assert.match(response.headers.get("cache-control"), /no-store/);
  assert.match(response.headers.get("content-security-policy"), /frame-ancestors 'none'/);
  assert.match(response.headers.get("content-security-policy"), /form-action 'self'/);
  const html = await response.text();
  assert.ok(html.includes(build.sha256) && html.includes(build.statement));
  assert.ok(html.includes("&lt;sample&gt; &amp; terms"));
  assert.match(html, /<input [^>]*type="checkbox"[^>]*required/);
  assert.doesNotMatch(html, /\bchecked\b|@example\.test/);
  const notices = await request(path + "/notices");
  assert.equal(notices.status, 200);
  assert.equal(hash(await notices.bytes()), build.noticesSha256);
  assert.equal(rows().length, 0);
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
  await denied(await submit(id, { user: null }), 403);
  await denied(await submit(id.replace(/^./, char => char === "0" ? "1" : "0")), 403);
  assert.equal(rows().length, 0);
});

test("a review belongs to one recipient, architecture, package, source revision and set of terms", async t => {
  const { review, submit, rows, build } = setup(t);
  const id = await review();
  await denied(await submit(id, { user: "bob" }), 403);
  await denied(await submit(id, { url: "/windows/market-x86" }), 403);
  await denied(await submit(id, { url: "/windows/trades-x64" }), 403);
  for (const field of ["commit", "version", "agreement", "statement", "conditions", "sha256", "noticesSha256"]) {
    const value = build[field];
    build[field] = field.toLowerCase().endsWith("sha256") ? hash("replacement") : value + " changed";
    await denied(await submit(id), 403);
    build[field] = value;
  }
  assert.equal(rows().length, 0);
});

test("a review expires after 15 minutes even under a fresh sign-in", async t => {
  const { review, submit, advance, rows } = setup(t);
  const id = await review();
  advance(900);
  await denied(await submit(id), 403);
  assert.equal(rows().length, 0);
});

test("parallel submissions and retries produce one attachment and one pseudonymous receipt", async t => {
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
    request_id: id.split(".")[0], recipient_hash: hash(env.ACCESS_ISSUER + "\nalice"), accepted_at: start,
    build: "market-x64", version: build.version, source_commit: build.commit, filename: build.filename,
    package_sha256: build.sha256, notices_sha256: build.noticesSha256, conditions_sha256: build.conditionsSha256,
    agreement_sha256: hash(JSON.stringify([build.agreement, build.conditions, build.statement])), statement: build.statement,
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

test("the rolling limit spans products and applies independently to each recipient", async t => {
  const { review, submit, rows, advance, env } = setup(t);
  for (let index = 0; index < 9; index++) assert.equal((await submit(await review())).status, 200);
  await race(env, submit, await review(), await review());
  const url = "/windows/trades-x86";
  await denied(await submit(await review(url), { url }), 409);
  assert.equal((await submit(await review(url, "bob"), { url, user: "bob" })).status, 200);
  advance(900);
  assert.equal((await submit(await review(url), { url })).status, 200);
  assert.equal(rows().length, 12);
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
