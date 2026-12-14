// Apply before paint. A file URL can have a separate storage area per page.
function setTheme(value) {
  document.documentElement.dataset.theme = value;
  document.querySelector('meta[name="theme-color"]').content =
    value === "dark" ? "#0d1919" : "#f8faf9";
}
let initial = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
try {
  const saved = localStorage.getItem("trading-theme");
  if (saved === "dark" || saved === "light") initial = saved;
} catch { /* Storage is optional. */ }
setTheme(initial);
