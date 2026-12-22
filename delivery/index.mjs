import windows from "./entry.mjs";
export default {
  scheduled: windows.scheduled,
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.origin === "https://limdex.app" &&
        (url.pathname.startsWith("/windows/") ||
         (request.method === "GET" && ["/downloads", "/downloads.html"].includes(url.pathname)))) {
      return windows.fetch(request, env);
    }
    const packages = new Map([
      ["/downloads/adurite-helper.zip", "adurite-helper.zip"],
      ["/downloads/catalog-setup.zip", "catalog-setup.zip"],
      ["/downloads/credential-sync-setup.zip", "credential-sync-setup.zip"],
    ]);
    const packageName = packages.get(url.pathname);
    const restricted = /^\/(windows|downloads\/|objects\/)/i.test(url.pathname) || /\.(zip|exe|xpi|crx)$/i.test(url.pathname);
    if (url.origin !== "https://limdex.app" || !["HEAD","GET"].includes(request.method) ||
        (restricted && !packageName))
      return new Response("Not found", {status:404,headers:{"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"}});
    const res = await env.ASSETS.fetch(request);
    const headers = new Headers(res.headers);
    if (packageName && res.ok) {
      headers.set("Content-Type","application/zip");
      headers.set("Content-Disposition",`attachment; filename="${packageName}"`);
    }
    headers.set("Cache-Control","no-cache, no-transform");
    headers.set("X-Content-Type-Options","nosniff");
    headers.set("X-Frame-Options","DENY");
    headers.set("Referrer-Policy","no-referrer");
    return new Response(res.body,{status:res.status,statusText:res.statusText,headers});
  }
};
