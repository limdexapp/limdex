const select = (selector) => document.querySelector(selector);
const theme = select("#theme");
theme.onclick = () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  setTheme(next);
  try { localStorage.setItem("trading-theme", next); } catch { /* Private mode. */ }
};

const products = select(".products");
const menu = select("#mobile");
function toggle(button, open) {
  button.setAttribute("aria-expanded", String(open));
  document.getElementById(button.getAttribute("aria-controls")).classList.toggle("open", open);
}
menu.onclick = () => {
  const opened = menu.getAttribute("aria-expanded") !== "true";
  toggle(menu, opened);
  if (opened) select(".products summary").focus();
};
function closeOutside(event) {
  if (!products.contains(event.target)) products.open = false;
  if (!event.target.closest("header")) toggle(menu, false);
}
document.addEventListener("click", closeOutside);
document.addEventListener("focusin", closeOutside);
document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;
  if (products.open) {
    products.open = false;
    select("summary").focus();
  } else if (menu.getAttribute("aria-expanded") === "true") {
    toggle(menu, false);
    menu.focus();
  }
});

const copies = select("fieldset");
if (copies) {
  const refresh = () => {
    let available = 0;
    for (const box of copies.querySelectorAll("input")) {
      box.nextElementSibling.textContent = box.checked ? "Protected" : "Eligible";
      if (!box.checked) available++;
    }
    select("output").textContent = available + (available === 1
      ? " copy eligible for trade" : " copies eligible for trade");
  };
  copies.onchange = refresh;
  window.addEventListener("pageshow", refresh);
  refresh();
}

const search = select(".search input");
if (search) {
  const browse = select("#browse");
  const results = select("#results");
  const guides = select("#guides");
  browse.onclick = () => toggle(browse, !guides.classList.contains("open"));
  function filter() {
    const query = search.value.trim().toLowerCase();
    const words = query.split(/\s+/);
    const matches = query ? guideIndex.filter(row => {
      const text = row.slice(1).join(" ").toLowerCase();
      return words.every(word => text.includes(word));
    }) : [];
    guides.hidden = browse.hidden = Boolean(query);
    results.hidden = !query;
    results.replaceChildren();
    for (const [href, guide, section] of matches) {
      const link = document.createElement("a");
      link.href = href;
      link.textContent = section;
      const label = document.createElement("small");
      label.textContent = guide;
      link.append(label);
      results.append(link);
    }
    select("#count").textContent = !query ? "" : matches.length
      ? matches.length + (matches.length === 1 ? " result" : " results")
      : "No matches. Try “settings” or “serial”.";
  }
  search.oninput = filter;
  search.onkeydown = (event) => {
    if (event.key === "Enter") results.querySelector("a")?.click();
  };
  results.onclick = () => {
    search.value = "";
    filter();
  };
  window.addEventListener("pageshow", filter);
  filter();
}
