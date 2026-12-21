import { headers, problem, reviewPage } from "./pages.mjs";

const encoder = new TextEncoder();
const seconds = () => Math.floor(Date.now() / 1000);
const hex = bytes => Array.from(new Uint8Array(bytes), n => n.toString(16).padStart(2, "0")).join("");
const digest = async text => hex(await crypto.subtle.digest("SHA-256", encoder.encode(text)));
const lifetime = 15 * 60;
const cookieName = "__Host-limdex-review";
const randomId = () => hex(crypto.getRandomValues(new Uint8Array(16)));

// Keep forms in their original browser without putting a browser ID in receipts.
function reviewCookie(request) {
  const values = (request.headers.get("Cookie") || "").split(";")
    .map(part => part.trim()).filter(part => part.startsWith(cookieName + "="));
  if (values.length !== 1) return null;
  const value = values[0].slice(cookieName.length + 1);
  return /^[0-9a-f]{32}$/.test(value) ? value : null;
}

const keyPattern = /^\/windows\/((market|trades)-(x64|x86))(\/notices|\/setup)?$/;
const hashPattern = /^[a-f0-9]{64}$/;
const unavailable = () => problem(503, "Download unavailable", "Try again later or build from source on the Downloads page.");

function configured(env, url) {
  return env.ENABLED === "true" && url.protocol === "https:" && url.origin === env.SITE_ORIGIN &&
    env.WINDOWS_LIMIT && hashPattern.test(env.RECEIPT_SECRET) && env.PACKAGES && env.RECEIPTS;
}

// Bind the statement, documents, app, architecture, build and browser to this one review.
async function grant(env, browser, key, build, id, issued) {
  const terms = await digest(JSON.stringify([build.agreement, build.conditions, build.statement, build.siteTermsSha256]));
  const data = [2, env.SITE_ORIGIN, browser, key, build.product, build.arch, build.version, build.commit,
    build.filename, build.sha256, build.noticesSha256, build.conditionsSha256, terms, id, issued];
  const secret = await crypto.subtle.importKey("raw", encoder.encode(env.RECEIPT_SECRET),
    {name: "HMAC", hash: "SHA-256"}, false, ["sign", "verify"]);
  return { secret, message: encoder.encode(JSON.stringify(data)), terms };
}

async function challenge(env, browser, key, build) {
  const id = randomId();
  const issued = seconds();
  const { secret, message } = await grant(env, browser, key, build, id, issued);
  return id + "." + issued + "." + hex(await crypto.subtle.sign("HMAC", secret, message));
}

async function decision(request, env, browser, key, build) {
  if (request.headers.get("Origin") !== env.SITE_ORIGIN ||
      ![null, "same-origin"].includes(request.headers.get("Sec-Fetch-Site")) ||
      request.headers.get("Content-Type") !== "application/x-www-form-urlencoded" ||
      request.headers.has("Content-Encoding") || !request.body ||
      Number(request.headers.get("Content-Length")) > 512) return null;
  const reader = request.body.getReader();
  const bytes = new Uint8Array(512);
  let used = 0;
  while (true) {
    const {done, value} = await reader.read();
    if (done) break;
    if (used + value.length > bytes.length) {
      await reader.cancel();
      return null;
    }
    bytes.set(value, used);
    used += value.length;
  }
  const fields = new URLSearchParams(new TextDecoder().decode(bytes.subarray(0, used)));
  if (fields.size !== 2 || fields.get("accept") !== "yes") return null;
  const match = /^([0-9a-f]{32})\.(\d{10})\.([0-9a-f]{64})$/.exec(fields.get("request"));
  if (!match) return null;
  const [, id, timestamp, signature] = match;
  const issued = Number(timestamp);
  if (issued > seconds() || seconds() - issued >= lifetime) return null;
  const { secret, message, terms } = await grant(env, browser, key, build, id, issued);
  const mac = Uint8Array.from(signature.match(/../g), pair => parseInt(pair, 16));
  if (!await crypto.subtle.verify("HMAC", secret, mac, message)) return null;
  return { id, terms, issued };
}

// Reject replays before opening large objects. The atomic insert also protects concurrent submissions.
async function alreadyUsed(db, id) {
  const row = await db.prepare("SELECT EXISTS(SELECT 1 FROM windows_receipts WHERE request_id = ?) AS used")
    .bind(id).first();
  return row.used !== 0;
}

const retry = review => problem(409, "Already submitted",
  "Start a new review to download this build again.", review);

async function record(db, key, build, consent) {
  const now = seconds();
  if (now - consent.issued >= lifetime) return false;
  const result = await db.prepare(`INSERT INTO windows_receipts
    (request_id, accepted_at, build, version, source_commit, filename,
     package_sha256, notices_sha256, conditions_sha256, agreement_sha256, statement)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(request_id) DO NOTHING`)
    .bind(consent.id, now, key, build.version, build.commit, build.filename, build.sha256,
      build.noticesSha256, build.conditionsSha256, consent.terms, build.statement)
    .run();
  return result.success && result.meta.changes === 1;
}

async function object(bucket, hash, size, suffix = ".zip") {
  if (!hashPattern.test(hash) || !Number.isSafeInteger(size) || size <= 0 || size > 100 * 1024 * 1024) return null;
  const name = hash + suffix;
  const file = await bucket.get(name);
  if (!file) return null;
  if (file.size !== size) {
    await file.body.cancel();
    return null;
  }
  // R2 verifies supplied SHA-256 at upload. Some upload clients only send MD5.
  if (file.checksums?.sha256) {
    if (hex(file.checksums.sha256) === hash) return file.body;
    await file.body.cancel();
    return null;
  }
  // Hash without buffering a Windows executable in memory. Reopen only that version.
  const stream = new crypto.DigestStream("SHA-256");
  await file.body.pipeTo(stream);
  if (hex(await stream.digest) !== hash) return null;
  const same = await bucket.get(name, { onlyIf: { etagMatches: file.etag } });
  if (same?.body && same.version === file.version && same.size === size) return same.body;
  if (same?.body) await same.body.cancel();
  return null;
}

// Use a fresh asset request without visitor cookies, range headers or validators.
// A partial rollout must never record assent against different terms.
async function termsMatch(env, build) {
  const page = await env.ASSETS.fetch(new Request(env.SITE_ORIGIN + "/docs-terms"));
  if (page.status !== 200 || !page.headers.get("content-type")?.startsWith("text/html")) return false;
  return hex(await crypto.subtle.digest("SHA-256", await page.arrayBuffer())) === build.siteTermsSha256;
}

function download(stream, name) {
  return new Response(stream, {headers: {
    ...headers(name.endsWith(".exe") ? "application/octet-stream" : "application/zip"),
    "Content-Disposition": 'attachment; filename="' + name + '"',
  }});
}

async function windows(request, env, url, manifest) {
  const route = keyPattern.exec(url.pathname);
  if (!route || url.search || !configured(env, url))
    return problem(404, "Download unavailable", "Choose a Windows app on the Downloads page.");
  const [, key, app, arch, variant] = route;
  const notices = variant === "/notices";
  const setup = variant === "/setup";
  let build = manifest.builds[key];
  const prefix = app === "market" ? "rolimons-app" : "trade-bot-ecosystem";
  if (manifest.schema !== 1 || build.arch !== arch ||
      build.filename !== prefix + "-windows-" + arch + ".zip" ||
      !hashPattern.test(build.sha256) || !hashPattern.test(build.noticesSha256) ||
      !hashPattern.test(build.siteTermsSha256)) return unavailable();
  if (setup) {
    const installer = build.setup;
    if (!installer || installer.archive !== build.sha256 || !hashPattern.test(installer.sha256) ||
        !Number.isSafeInteger(installer.size) || installer.size <= 0 || installer.size > 100 * 1024 * 1024 ||
        installer.filename !== "limdex-" + key + "-setup.exe") return unavailable();
    build = { ...build, filename: installer.filename, sha256: installer.sha256, size: installer.size };
  }
  const suffix = setup ? ".exe" : ".zip";
  const review = "/windows/" + key + (setup ? "/setup" : "");
  if (request.method !== "GET" && (request.method !== "POST" || notices))
    return problem(405, "Review required", "Open the review page to continue.", review);
  // Cloudflare supplies the client address at the edge. Keep it out of the database.
  const source = request.headers.get("CF-Connecting-IP") || "unknown";
  const limitKey = await digest(JSON.stringify(["limit", env.RECEIPT_SECRET,
    Math.floor(seconds() / 3600), request.method, source]));
  const limit = await env.WINDOWS_LIMIT.limit({ key: limitKey });
  if (!limit.success) {
    const response = problem(429, "Too many requests", "Wait a minute and try again.", review);
    response.headers.set("Retry-After", "60");
    return response;
  }
  const cookie = reviewCookie(request);
  if (request.method === "GET") {
    const packet = await object(env.PACKAGES, build.noticesSha256, build.noticesSize);
    if (!packet) return unavailable();
    if (notices) return download(packet, key + "-notices.zip");
    await packet.cancel();
    const info = await env.PACKAGES.head(build.sha256 + suffix);
    if (!info || info.size !== build.size || await digest(build.conditions) !== build.conditionsSha256 ||
        !await termsMatch(env, build))
      return unavailable();
    const browser = cookie || randomId();
    const page = reviewPage(key, build, await challenge(env, browser, key, build));
    page.headers.set("Set-Cookie", cookieName + "=" + browser +
      "; Path=/; Max-Age=" + lifetime + "; HttpOnly; Secure; SameSite=Strict");
    return page;
  }
  if (!cookie) return problem(403, "Review this build again",
    "Allow cookies for this site and submit the form in the same browser.", review);
  const consent = await decision(request, env, cookie, key, build);
  if (!consent)
    return problem(403, "Review the terms again", "This request is incomplete or has expired.", review);
  if (await alreadyUsed(env.RECEIPTS, consent.id)) return retry(review);
  if (!await termsMatch(env, build)) return unavailable();
  const packet = await object(env.PACKAGES, build.noticesSha256, build.noticesSize);
  if (!packet) return unavailable();
  await packet.cancel();
  const file = await object(env.PACKAGES, build.sha256, build.size, suffix);
  if (!file) return unavailable();
  try {
    if (await record(env.RECEIPTS, key, build, consent))
      return download(file, build.filename);
  } catch {
    await file.cancel();
    return unavailable();
  }
  await file.cancel();
  return retry(review);
}

export function delivery(manifest) {
  return {
    async fetch(request, env) {
      const url = new URL(request.url);
      try {
        if (/^\/windows(?:\/|$)/.test(url.pathname)) return await windows(request, env, url, manifest);
        if (request.method !== "GET" || !["/downloads", "/downloads.html"].includes(url.pathname) ||
            !configured(env, url)) return await env.ASSETS.fetch(request);
        // A validator for the static page must never yield a 304 after activation.
        const fresh = new Request(request);
        for (const name of ["If-None-Match", "If-Modified-Since", "If-Range", "Range"])
          fresh.headers.delete(name);
        const response = await env.ASSETS.fetch(fresh);
        if (response.status !== 200 || !response.headers.get("content-type")?.startsWith("text/html"))
          return response;
        return enableDownloads(response, url, manifest);
      } catch {
        return unavailable();
      }
    },
    async scheduled(_event, env) {
      await env.RECEIPTS.prepare("DELETE FROM windows_receipts WHERE accepted_at < ?")
        .bind(seconds() - 365 * 86400).run();
    },
  };
}

function enableDownloads(response, url, manifest) {
  const arch = url.searchParams.get("arch") === "x86" ? "x86" : "x64";
  const html = new HTMLRewriter();
  for (const [app, tab] of [["market", "rolimons"], ["trades", "trade-bot"]]) {
    const build = manifest.builds[app + "-" + arch];
    if (!build || !/^[0-9a-f]{40}$/.test(build.commit)) continue;
    const variant = build.setup ? "/setup" : "";
    const selector = "#" + tab + '[data-windows-revision="' + build.commit + '"]';
    html.on(selector + " [data-build]", {
      element(link) {
        link.removeAttribute("data-build").setAttribute("data-package", app)
          .setAttribute("href", "/windows/" + app + "-" + arch + variant).setInnerContent("Download for Windows");
        link.after('<a class="text" data-build href="#build-' + tab + '"><span data-build-label>Build from source</span></a>' +
          '<noscript class="package-links"><a href="/windows/' + app + '-x64' + variant + '">Windows x64</a> · ' +
          '<a href="/windows/' + app + '-x86' + variant + '">Windows x86</a></noscript>', {html: true});
      },
    });
    html.on(selector + " [data-build-overview]", {
      element(note) {
        note.removeAttribute("data-build-overview").setInnerContent(build.setup
          ? "Setup installs WebView2 and Visual C++ if needed."
          : "Includes Python. Requires WebView2 and Visual C++ v14.");
      },
    });
    html.on(selector + " [data-requirements]", {
      element(label) { label.setInnerContent("Build from source and setup"); },
    });
    html.on(selector + " [data-release-info]", {
      element(meta) { meta.setInnerContent("Windows · v" + build.version + (build.setup ? " · Setup EXE" : " · ZIP") + " · Unsigned"); },
    });
    html.on(selector + " [data-zip-check]", {
      element(note) {
        note.before("<p>For manual ZIP downloads, use the hash and revision on the agreement page.</p>", {html: true});
        note.before("<h4>Source builds</h4>", {html: true});
      },
    });
  }
  const result = html.transform(response);
  for (const name of ["ETag", "Last-Modified", "Content-Length"]) result.headers.delete(name);
  result.headers.set("Cache-Control", "private, no-store");
  return result;
}
