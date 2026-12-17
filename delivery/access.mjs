// Cloudflare Access identity for the agreement and download routes.
const encoder = new TextEncoder();
const decoder = new TextDecoder("utf-8", { fatal: true });
const algorithm = { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" };
const team = /^https:\/\/[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.cloudflareaccess\.com$/;
const identifier = value => typeof value === "string" && /^[A-Za-z0-9._-]{1,128}$/.test(value);
const now = () => Math.floor(Date.now() / 1000);

function decode(segment) {
  if (!/^[A-Za-z0-9_-]+$/.test(segment)) throw new Error("Invalid segment");
  const encoded = segment.replaceAll("-", "+").replaceAll("_", "/");
  const bytes = atob(encoded.padEnd(Math.ceil(encoded.length / 4) * 4, "="));
  if (btoa(bytes).replace(/=+$/, "") !== encoded) throw new Error("Invalid encoding");
  return Uint8Array.from(bytes, c => c.charCodeAt(0));
}

async function publicKeys(issuer) {
  const response = await fetch(issuer + "/cdn-cgi/access/certs", {
    redirect: "manual", signal: AbortSignal.timeout(5000),
  });
  if (!response.ok) return null;
  const jwks = await response.json();
  if (!Array.isArray(jwks.keys) || !jwks.keys.length || jwks.keys.length > 10) return null;
  const imported = new Map();
  for (const key of jwks.keys) {
    if (key.kty !== "RSA" || key.alg !== "RS256" || key.use !== "sig" ||
        !identifier(key.kid) || imported.has(key.kid) || "d" in key) return null;
    const publicKey = await crypto.subtle.importKey("jwk", key, algorithm, false, ["verify"]);
    if (publicKey.algorithm.modulusLength < 2048) return null;
    imported.set(key.kid, publicKey);
  }
  return imported;
}

// Concurrent requests can share a key refresh. Only imported public keys survive it.
let cache;
async function signingKey(issuer, kid) {
  const time = now();
  const initial = cache?.issuer !== issuer;
  if (initial) cache = { issuer, keys: new Map(), expires: 0, refresh: 0 };
  const entry = cache;
  if (time < entry.expires && entry.keys.has(kid)) return entry.keys.get(kid);
  if (time >= entry.refresh) {
    // Bound unknown-key retries and recover if the request doing the fetch is cancelled.
    entry.refresh = time + 30;
    entry.pending = publicKeys(issuer).catch(() => null);
  }
  const pending = entry.pending;
  if (!pending) return null;
  const keys = await pending;
  if (entry.pending === pending) {
    entry.pending = null;
    if (keys) {
      entry.keys = keys;
      entry.expires = time + 300;
      // Allow one immediate refresh if a new key appears after the first lookup.
      if (initial) entry.refresh = time;
    }
  }
  return now() < entry.expires ? entry.keys.get(kid) : null;
}

function validUser(claims, issuer, audience) {
  const time = now();
  return claims.iss === issuer && claims.type === "app" &&
    Array.isArray(claims.aud) && claims.aud.every(identifier) && claims.aud.includes(audience) &&
    Number.isSafeInteger(claims.iat) && claims.iat > 0 && claims.iat <= time &&
    Number.isSafeInteger(claims.exp) && time < claims.exp &&
    Number.isSafeInteger(claims.nbf) && claims.nbf > 0 && claims.nbf <= time &&
    !("common_name" in claims) && identifier(claims.sub) &&
    typeof claims.email === "string" && /^[^\s@]+@[^\s@]+$/.test(claims.email);
}

export async function recipient(request, env) {
  try {
    const { ACCESS_ISSUER: issuer, ACCESS_AUD: audience } = env;
    if (typeof issuer !== "string" || !team.test(issuer) || !identifier(audience)) return null;
    const token = request.headers.get("Cf-Access-Jwt-Assertion");
    if (!token || token.length > 16384) return null;
    const parts = token.split(".");
    if (parts.length !== 3) return null;
    const [header, payload, signature] = parts;
    const meta = JSON.parse(decoder.decode(decode(header)));
    if (meta.alg !== "RS256" || meta.typ !== "JWT" || !identifier(meta.kid) ||
        Object.keys(meta).some(field => !["alg", "kid", "typ"].includes(field))) return null;
    const claims = JSON.parse(decoder.decode(decode(payload)));
    if (!validUser(claims, issuer, audience)) return null;
    const bytes = decode(signature);
    const key = await signingKey(issuer, meta.kid);
    if (!key || !await crypto.subtle.verify(algorithm, key, bytes, encoder.encode(header + "." + payload)) ||
        now() >= claims.exp) return null;

    // Keep the signed-in email and the original token out of the receipt.
    const id = await crypto.subtle.digest("SHA-256", encoder.encode(issuer + "\n" + claims.sub));
    return Array.from(new Uint8Array(id), byte => byte.toString(16).padStart(2, "0")).join("");
  } catch {
    return null;
  }
}
