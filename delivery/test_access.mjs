import assert from "node:assert/strict";
import { createHash, generateKeyPairSync, sign } from "node:crypto";
import test from "node:test";
import { recipient } from "./access.mjs";

// The keys are generated locally and the cert endpoint is mocked in every test.
function signingPair(kid) {
  const { publicKey, privateKey } = generateKeyPairSync("rsa", { modulusLength: 2048 });
  const jwk = { ...publicKey.export({ format: "jwk" }), kid, alg: "RS256", use: "sig" };
  return { privateKey, jwk };
}

const first = signingPair("first");
const second = signingPair("second");
const start = 1800000000;
let team = 0;

function setup(t) {
  const env = { ACCESS_ISSUER: `https://test-${++team}.cloudflareaccess.com`, ACCESS_AUD: "downloads" };
  const claims = {
    iss: env.ACCESS_ISSUER, aud: [env.ACCESS_AUD], type: "app", sub: "user-123",
    email: "buyer@example.test", iat: start - 5, nbf: start - 5, exp: start + 600,
  };
  const expected = createHash("sha256").update(claims.iss + "\n" + claims.sub).digest("hex");
  let time = start;
  t.mock.method(Date, "now", () => time * 1000);
  const advance = seconds => { time += seconds; };
  const fetch = t.mock.method(globalThis, "fetch", async () => Response.json({ keys: [first.jwk] }));
  const encode = obj => Buffer.from(JSON.stringify(obj)).toString("base64url");
  function token(payload = {}, header = {}, pair = first) {
    const meta = { alg: "RS256", typ: "JWT", kid: pair.jwk.kid, ...header };
    const content = encode(meta) + "." + encode({ ...claims, ...payload });
    return content + "." + sign("sha256", Buffer.from(content), pair.privateKey).toString("base64url");
  }
  const check = (jwt, settings = env) => recipient(new Request("https://limdex.test/windows/market-x64", {
    headers: {
      ...(jwt === null ? {} : { "Cf-Access-Jwt-Assertion": jwt }),
      "Cf-Access-Authenticated-User-Email": "untrusted@example.test",
    },
  }), settings);
  return { env, expected, fetch, token, check, advance };
}

test("a redirect from the certificate endpoint cannot supply verification keys", async t => {
  const { fetch, check, token } = setup(t);
  fetch.mock.mockImplementation(async () => Response.json({ keys: [first.jwk] }, {
    status: 302, headers: { Location: "https://another.example.test" },
  }));
  assert.equal(await check(token()), null);
  assert.equal(fetch.mock.callCount(), 1);
});

test("a signed human application identity gives a stable, issuer-scoped subject hash", async t => {
  const { env, expected, fetch, token, check } = setup(t);
  assert.equal(await check(token()), expected);
  assert.equal(await check(token({ aud: ["other", env.ACCESS_AUD], email: "new@example.test" })), expected);
  const another = await check(token({ sub: "user-456" }));
  assert.match(another, /^[0-9a-f]{64}$/);
  assert.notEqual(another, expected);
  assert.equal(fetch.mock.callCount(), 1);
  const [url, options] = fetch.mock.calls[0].arguments;
  assert.equal(url, env.ACCESS_ISSUER + "/cdn-cgi/access/certs");
  assert.equal(options.redirect, "manual");
  assert.ok(options.signal instanceof AbortSignal);
  assert.equal(options.headers, undefined);
});

test("rejects missing, malformed, oversized, duplicate and unsupported assertions before fetching keys", async t => {
  const { fetch, token, check } = setup(t);
  const jwt = token();
  for (const value of [null, "", "a.b.c", jwt + ".", jwt + ", " + jwt, jwt + "=", "a".repeat(16385)]) {
    assert.equal(await check(value), null);
  }
  for (const meta of [
    { alg: "none" }, { alg: "HS256" }, { typ: "unknown" }, { kid: "" }, { kid: "../bad" },
    { jku: "https://example.test" }, { jwk: second.jwk }, { crit: ["unsupported"] },
  ]) assert.equal(await check(token({}, meta)), null);
  assert.equal(fetch.mock.callCount(), 0);
});

test("rejects untrusted origins, wrong application, service tokens and invalid claim times", async t => {
  const { env, fetch, token, check } = setup(t);
  for (const iss of [
    "http://test.cloudflareaccess.com", "https://test.cloudflareaccess.com.other.test",
    env.ACCESS_ISSUER + "/path", "https://user@test.cloudflareaccess.com",
  ]) assert.equal(await check(token({ iss }), { ...env, ACCESS_ISSUER: iss }), null);
  assert.equal(await check(token(), {}), null);
  for (const payload of [
    { iss: "https://other.cloudflareaccess.com" }, { aud: ["other"] }, { aud: env.ACCESS_AUD },
    { aud: [null, env.ACCESS_AUD] }, { type: "org" }, { sub: "" }, { sub: 123 },
    { common_name: "service-token" }, { email: undefined }, { email: "invalid" },
    { exp: start }, { exp: String(start + 5) }, { iat: start + 1 }, { nbf: start + 1 },
    { iat: undefined }, { nbf: undefined }, { exp: undefined },
  ]) assert.equal(await check(token(payload)), null);
  assert.equal(fetch.mock.callCount(), 0);
});

test("matching headers cannot substitute for a valid signature or extend a session", async t => {
  const { fetch, token, check, advance } = setup(t);
  const original = token();
  const parts = original.split(".");
  parts[1] = token({ sub: "different" }).split(".")[1];
  assert.equal(await check(parts.join(".")), null);
  assert.equal(await check(token({}, { kid: first.jwk.kid }, second)), null);
  assert.equal(fetch.mock.callCount(), 1);
  advance(301);
  fetch.mock.mockImplementation(async () => {
    advance(1);
    return Response.json({ keys: [first.jwk] });
  });
  assert.equal(await check(token({ exp: start + 302 })), null);
  assert.equal(fetch.mock.callCount(), 2);
});

test("simultaneous valid requests share the first key lookup", async t => {
  const { expected, fetch, check, token } = setup(t);
  const jwt = token();
  const requests = Array.from({ length: 12 }, () => check(jwt));
  assert.deepEqual(await Promise.all(requests), requests.map(() => expected));
  assert.equal(fetch.mock.callCount(), 1);
});

test("rotating keys overlap, unknown IDs are rate limited and retired keys expire", async t => {
  const { expected, fetch, check, token, advance } = setup(t);
  const old = token();
  const current = token({}, {}, second);
  assert.equal(await check(old), expected);
  fetch.mock.mockImplementation(async () => Response.json({ keys: [first.jwk, second.jwk] }));
  assert.equal(await check(current), expected);
  assert.equal(await check(old), expected);
  for (let i = 0; i < 5; i++) assert.equal(await check(token({}, { kid: "unknown-" + i })), null);
  assert.equal(fetch.mock.callCount(), 2);
  advance(300);
  fetch.mock.mockImplementation(async () => Response.json({ keys: [second.jwk] }));
  assert.equal(await check(old), null);
  assert.equal(await check(current), expected);
  assert.equal(fetch.mock.callCount(), 3);
});

test("a failed refresh preserves valid keys only until the original expiry", async t => {
  const { expected, fetch, check, token, advance } = setup(t);
  assert.equal(await check(token()), expected);
  fetch.mock.mockImplementation(async () => { throw new Error("offline"); });
  advance(280);
  assert.equal(await check(token({}, {}, second)), null);
  assert.equal(await check(token()), expected);
  advance(20);
  assert.equal(await check(token()), null);
  assert.equal(fetch.mock.callCount(), 2);
  advance(10);
  fetch.mock.mockImplementation(async () => Response.json({ keys: [first.jwk] }));
  assert.equal(await check(token()), expected);
  assert.equal(fetch.mock.callCount(), 3);
});

test("invalid or unavailable cert sets fail closed and allow recovery after cooldown", async t => {
  const { expected, fetch, check, token, advance } = setup(t);
  const key = first.jwk;
  const jwt = token();
  const responses = [
    new Response("unavailable", { status: 503 }), new Response("bad JSON"),
    ...[[], [key, key], [{ ...key, use: "enc" }], [{ ...key, alg: "RS512" }],
      [{ ...key, d: "invalid" }], [{ ...key, n: "AQAB" }], [key, null]]
      .map(keys => Response.json({ keys })),
  ];
  for (const response of responses) {
    fetch.mock.mockImplementation(async () => response);
    assert.equal(await check(jwt), null);
    assert.equal(await check(jwt), null);
    advance(30);
  }
  assert.equal(fetch.mock.callCount(), responses.length);
  fetch.mock.mockImplementation(async () => Response.json({ keys: [key] }));
  assert.equal(await check(jwt), expected);
});
