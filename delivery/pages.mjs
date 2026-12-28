const escape = text => text.replaceAll("&", "&amp;").replaceAll("<", "&lt;")
  .replaceAll(">", "&gt;").replaceAll('"', "&quot;");

export function headers(type) {
  return {
    "Content-Type": type,
    "Cache-Control": "private, no-store, no-transform",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "X-Robots-Tag": "noindex, nofollow",
    "Referrer-Policy": "same-origin",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), geolocation=(), microphone=(), payment=(), usb=()",
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; " +
      "font-src data:; img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
  };
}

function page(title, content, status = 200) {
  return new Response(`<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#f5f5f7"><title>${escape(title)} · Limdex</title>
<link rel="icon" href="/assets/mark.svg" type="image/svg+xml">
<link rel="stylesheet" href="/assets/palette.css">
<script src="/theme.js"></script><link rel="stylesheet" href="/style.css">
</head><body><main class="wrap windows-review">
<a href="/index.html" class="brand"><img src="/assets/mark.svg" width="32" height="32" alt="">Limdex</a>
${content}</main></body></html>`, { status, headers: headers("text/html; charset=utf-8") });
}

export function problem(status, title, reason, path = "/downloads.html") {
  return page(title, `<h1>${escape(title)}</h1><p>${escape(reason)}</p>
    <a class="button" href="${path}">${path.startsWith("/windows/") ? "Review again" : "Back to downloads"}</a>`, status);
}

export function reviewPage(key, build, challenge) {
  const product = escape(build.product);
  const tab = key.startsWith("market-") ? "rolimons" : "trade-bot";
  const back = "/downloads.html" + (build.arch === "x86" ? "?arch=x86" : "") + "#" + tab;
  const base = "/windows/" + key;
  const msi = build.filename.endsWith(".msi");
  const setup = msi || build.filename.endsWith(".exe");
  const format = msi ? "MSI Installer" : setup ? "Setup EXE" : "ZIP";
  const path = base + (setup ? "/setup" : "");
  const size = (build.size / 1000000).toFixed(1);
  return page(build.product + " for Windows", `<h1>${product}</h1>
<p class="package-meta">Windows ${build.arch} · v${escape(build.version)} · ${size}&nbsp;MB ${format} · Unsigned</p>
${setup ? `<p>${msi ? "Run the installer to install the app for your Windows account and add a Start menu shortcut." : "Run setup to install the app and any missing Microsoft runtimes."} <a href="${base}">Prefer a manual ZIP?</a></p>`
    : build.setup ? `<p><a href="${base}/setup">Use Windows setup instead</a></p>` : ""}
<h2>Terms for Microsoft components in Python</h2>
${build.agreement.split("\n\n").map(text => "<p>" + escape(text) + "</p>").join("")}
<details><summary>Full Windows conditions</summary><div class="conditions">${escape(build.conditions)}</div></details>
<details><summary>Verify this ${setup ? "installer" : "ZIP"}</summary>
<p>${escape(build.filename)}</p><p>SHA-256</p><code class="digest">${build.sha256}</code>
<p>App source commit</p><code class="digest">${build.commit}</code>
<p><a href="/docs-install.html?product=${tab}${build.arch === "x86" ? "&amp;arch=x86" : ""}#part-1">How to check your download</a></p></details>
<a class="notices" href="${base}/notices">Licenses and notices (ZIP)</a>
<p class="age"><a href="/docs-terms.html">Limdex Terms of Use</a> · Ages 13+<br>
If you’re 13–17, a parent or guardian must review and accept with you.${tab === "rolimons" ? "<br>Adurite requires age 18 or older." : ""}</p>
<form method="post" action="${path}" autocomplete="off">
<input type="hidden" name="request" value="${challenge}">
<label><input name="accept" type="checkbox" value="yes" required>
<span>${escape(build.statement)}</span></label>
<p class="privacy">We keep the build, terms and acceptance time for 365 days.
<a href="/docs-privacy-policy.html#part-2">Privacy</a></p>
<div class="actions"><button type="submit" class="button">Agree and download</button>
<a class="text" href="${back}">Cancel</a></div></form>`);
}
