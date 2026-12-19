"use strict";
const select = (selector) => document.querySelector(selector);
const all = (selector) => [...document.querySelectorAll(selector)];
const theme = select("#theme");
function syncTheme() {
  const light = document.documentElement.dataset.theme === "light";
  const next = light ? "dark" : "light";
  theme.setAttribute("aria-label", "Switch to " + next + " theme");
  // Override the system preference while preserving picture's responsive crops.
  for (const source of all("source[data-light-media]")) {
    const media = light ? source.dataset.lightMedia : "not all";
    if (source.media !== media) source.media = media;
  }
  for (const shot of all(".shot[data-light-href]")) {
    shot.dataset.darkHref ??= shot.getAttribute("href");
    shot.href = light ? shot.dataset.lightHref : shot.dataset.darkHref;
  }
}
theme.onclick = () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  setTheme(next);
  syncTheme();
  try { localStorage.setItem("trading-theme", next); } catch { /* Storage is optional. */ }
};
window.addEventListener("pageshow", () => {
  try {
    const saved = localStorage.getItem("trading-theme");
    if (["light", "dark"].includes(saved)) setTheme(saved);
  } catch { /* Keep the current preference. */ }
  syncTheme();
});
syncTheme();

const menu = select("#mobile");
const navigation = select("#navigation");
function toggle(button, open) {
  button.setAttribute("aria-expanded", String(open));
  document.getElementById(button.getAttribute("aria-controls")).classList.toggle("open", open);
}
menu.onclick = () => {
  const open = menu.getAttribute("aria-expanded") !== "true";
  toggle(menu, open);
  if (open) {
    const browse = select("#browse");
    if (browse) toggle(browse, false);
    navigation.querySelector("a").focus();
  }
};
function closeOutside(event) {
  if (!navigation.contains(event.target) && !menu.contains(event.target)) toggle(menu, false);
}
document.addEventListener("click", closeOutside);
document.addEventListener("focusin", closeOutside);
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && navigation.classList.contains("open")) {
    event.preventDefault();
    toggle(menu, false);
    menu.focus();
  }
});
// Keep keyboard order aligned with the visible controls at both breakpoints.
const narrow = matchMedia("(max-width:760px)");
function alignMenu() {
  toggle(menu, false);
  if (narrow.matches) menu.parentNode.append(menu, navigation);
  else theme.before(menu, navigation);
}
narrow.addEventListener("change", alignMenu);
alignMenu();
window.addEventListener("pageshow", () => toggle(menu, false));

function resetCommand(command) {
  command.querySelector("pre").scrollTop = 0;
  command.querySelector(".copy").textContent = "Copy";
}

// Keep the chosen Windows target in the URL and the relevant guide links.
// Only the two compiled-in variants can affect commands, filenames or paths.
const architecture = all(".architecture");
if (architecture.length) {
  const links = all("a[href]:not([aria-current])").filter(a =>
    /^(?:downloads|docs-install|docs-source)\.html(?:#(?:trade-bot|rolimons|part-[14]))?$/.test(a.getAttribute("href"))
  );
  function choose(target) {
    const win32 = target === "x86";
    for (const group of architecture) {
      for (const input of group.querySelectorAll("input")) input.checked = input.value === target;
    }
    for (const link of all("[data-package]")) {
      const app = link.dataset.package;
      if (app === "market" || app === "trades") {
        link.href = "/windows/" + app + (win32 ? "-x86" : "-x64");
      }
    }
    for (const node of all("[data-x86]")) {
      node.dataset.x64 ??= node.textContent;
      node.textContent = win32 ? node.dataset.x86 : node.dataset.x64;
      const command = node.closest(".command");
      if (command) resetCommand(command);
    }
    for (const item of all("[data-x86-only]")) item.hidden = !win32;
    for (const link of links) {
      link.dataset.original ??= link.getAttribute("href");
      link.href = win32 ? link.dataset.original.replace(".html", ".html?arch=x86") : link.dataset.original;
    }
  }
  const restore = () => choose(new URLSearchParams(location.search).get("arch") === "x86" ? "x86" : "x64");
  for (const group of architecture) {
    group.onchange = event => {
      const target = event.target.value === "x86" ? "x86" : "x64";
      choose(target);
      const url = new URL(location.href);
      if (target === "x86") url.searchParams.set("arch", target);
      else url.searchParams.delete("arch");
      try { history.replaceState(null, "", url); } catch { /* Some file viewers restrict URL changes. */ }
    };
  }
  window.addEventListener("pageshow", restore);
  restore();
}

// Keep the guide link usable without JavaScript and for open-in-new-tab.
for (const link of all("[data-build]")) {
  const details = link.closest(".release").querySelector("details");
  const summary = details.querySelector("summary");
  details.addEventListener("toggle", () => {
    if (!details.open) resetCommand(details.querySelector(".command"));
  });
  link.onclick = event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    details.open = true;
    resetCommand(details.querySelector(".command"));
    summary.focus({preventScroll: true});
    summary.scrollIntoView({block: "start"});
  };
}

// Downloads uses the original section fragments. Home links to the selector itself.
const tabs = all('[role="tab"]');
if (tabs.length) {
  const tablist = select('[role="tablist"]');
  const downloads = tablist.classList.contains("download-tabs");
  const fragment = tab => "#" + (downloads ? tab.getAttribute("aria-controls") : tab.id);
  if (!downloads) {
    const vertical = matchMedia("(min-width:901px)");
    const orient = () => tablist.setAttribute("aria-orientation", vertical.matches ? "vertical" : "horizontal");
    vertical.addEventListener("change", orient);
    orient();
  }
  function show(tab) {
    select(".bar .button").href = downloads ? fragment(tab) : "downloads.html#" + tab.id.slice("pick-".length);
    for (const item of tabs) {
      const current = item === tab;
      item.tabIndex = current ? 0 : -1;
      item.setAttribute("aria-selected", String(current));
      document.getElementById(item.getAttribute("aria-controls")).hidden = !current;
    }
  }
  function restore() {
    // Helper anchors remain visible below every product without switching an open tab.
    if (downloads && ["#extensions", "#credential-sync", "#adurite-helper"].includes(location.hash)) {
      show(tabs.find(tab => tab.getAttribute("aria-selected") === "true") ||
        (location.hash === "#adurite-helper" ? select("#get-rolimons") : tabs[0]));
      return;
    }
    show(tabs.find(tab => fragment(tab) === location.hash) || tabs[0]);
  }
  for (const [index, item] of tabs.entries()) {
    if (downloads) document.getElementById(item.getAttribute("aria-controls")).setAttribute("role", "tabpanel");
    item.onclick = event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      show(item);
      history.replaceState(null, "", fragment(item));
    };
    item.onkeydown = event => {
      if (event.ctrlKey || event.altKey || event.metaKey) return;
      if (event.key === " ") {
        event.preventDefault();
        item.click();
        return;
      }
      const offsets = downloads ? { ArrowRight: 1, ArrowLeft: -1 } :
        { ArrowRight: 1, ArrowDown: 1, ArrowUp: -1, ArrowLeft: -1 };
      const n = event.key === "Home" ? 0 : event.key === "End" ? tabs.length - 1 :
        (index + offsets[event.key] + tabs.length) % tabs.length;
      if (tabs[n]) {
        event.preventDefault();
        tabs[n].focus();
        tabs[n].click();
      }
    };
  }
  window.addEventListener("pageshow", restore);
  window.addEventListener("hashchange", restore);
  // Reveal the panel before the browser scrolls to its fragment.
  if (downloads) {
    select('.helpers a[href="#catalog"]').onclick = event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      show(select("#get-catalog"));
    };
  }
  restore();
}

const reduceMotion = matchMedia("(prefers-reduced-motion:reduce)");
for (const demo of all(".demo")) {
  const frames = [...demo.querySelectorAll(".frame")];
  const change = demo.querySelector(".change");
  const play = demo.querySelector(".play");
  const labels = change.dataset.labels.split("|");
  let timer, index = 0;
  function show(step) {
    index = step;
    frames.forEach((frame, i) => { frame.hidden = i !== step; });
    change.textContent = labels[step];
  }
  function stop() {
    clearTimeout(timer);
    timer = null;
    play.textContent = index ? "Replay demo" : "Play demo";
  }
  change.onclick = () => { show(1 - index); stop(); };
  play.onclick = () => {
    if (timer) return stop();
    if (reduceMotion.matches) return;
    show(0);
    play.textContent = "Pause demo";
    timer = setTimeout(() => { show(1); stop(); }, 2400);
  };
  demo.querySelectorAll(".shot").forEach(shot => shot.addEventListener("click", stop));
  reduceMotion.addEventListener("change", stop);
  window.addEventListener("pagehide", stop);
  document.addEventListener("visibilitychange", () => { if (document.hidden) stop(); });
}

// Anchor destinations remain usable if the dialog API is unavailable.
const viewer = select("#viewer");
if (viewer.showModal) {
  const zoom = select("#zoom");
  const canvas = select(".canvas");
  function actual(on) {
    zoom.setAttribute("aria-pressed", String(on));
    zoom.textContent = on ? "Fit image" : "Actual size";
    canvas.scrollTo(0, 0);
  }
  for (const shot of all(".shot")) {
    shot.onclick = event => {
      if (event.ctrlKey || event.shiftKey || event.altKey || event.metaKey) return;
      event.preventDefault();
      const image = new Image();
      image.alt = shot.dataset.description;
      image.onerror = () => {
        if (!canvas.contains(image)) return;
        canvas.textContent = "Image unavailable. Restore the assets folder and reopen the page.";
        zoom.hidden = true;
      };
      image.src = shot.href;
      canvas.replaceChildren(image);
      zoom.hidden = false;
      actual(false);
      const credit = shot.hasAttribute("data-item-snapshot") && select("footer .source-credit");
      const label = select("#view-label");
      label.textContent = "Product screenshot";
      if (credit) label.replaceChildren(credit.cloneNode(true));
      viewer.showModal();
    };
  }
  zoom.onclick = () => actual(zoom.getAttribute("aria-pressed") !== "true");
  select("#close").onclick = () => viewer.close();
  viewer.onclick = event => { if (event.target === viewer) viewer.close(); };
  viewer.onclose = () => {
    // A queued close event can arrive after the next screenshot has opened.
    if (!viewer.open) canvas.replaceChildren();
  };
}

for (const button of all(".copy")) {
  let reset;
  button.onclick = async () => {
    const code = button.closest(".command").querySelector("code");
    clearTimeout(reset);
    try {
      const text = code.textContent;
      await navigator.clipboard.writeText(text);
      if (code.textContent !== text) return;
      button.textContent = "Copied";
    } catch {
      const range = document.createRange();
      range.selectNodeContents(code);
      const selection = getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      button.textContent = "Press Ctrl+C";
    }
    reset = setTimeout(() => { button.textContent = "Copy"; }, 3500);
  };
}

const search = select(".search-box input");
if (search) {
  const browse = select("#browse");
  const results = select("#results");
  const guides = select("#guides");
  const count = select("#count");
  const rows = Array.isArray(window.guideIndex) && window.guideIndex.filter(row =>
    Array.isArray(row) && row.length === 4 && row.every(field => typeof field === "string") &&
    /^(?:docs(?:-[a-z]+)*|catalog-privacy)\.html#part-[1-9][0-9]*$/.test(row[0])
  );
  if (navigator.platform.includes("Mac")) select(".search-box kbd").textContent = "⌘ K";
  browse.onclick = () => toggle(browse, !guides.classList.contains("open"));
  // Rank a named task ahead of a passing mention in a different guide.
  const arrows = { "↑": "up", "↓": "down", "←": "left", "→": "right" };
  const normalize = text => text.toLowerCase().replace(/sha-256/g, "sha256")
    .replace(/\b(?:key\s*bind(?:ing)?s?|hot\s*keys?|shortcuts?)\b/g, "shortcuts")
    .replace(/\bcontrol\b/g, "ctrl").replace(/\bescape\b/g, "esc")
    .replace(/[↑↓←→]/g, arrow => " " + arrows[arrow] + " ")
    .replace(/\barrow\s*(up|down|left|right)\b/g, "$1")
    .replace(/\b(32|64)bit\b/g, "$1 bit")
    .replace(/[^a-z0-9]+/g, " ").trim()
    .replace(/\b(ctrl d|ctrl drag|shift f10|alt up|alt down)\b/g, chord => chord.replace(" ", ""));
  const topics = {
    "docs.html#part-3": "extensions extension setup puzzle settings connected connection detected detection missing offline",
    "docs-install.html#part-1": "download checksum hash sha256 setup",
    "docs-source.html#part-4": "x32 x86 x64 wow64 32 64 bit build",
    "docs-trade-bot.html#part-1": "upgrade downgrade finder",
    "docs-trade-bot.html#part-3": "copy protection serial blacklist exclude",
    "docs-trade-bot.html#part-5": "quota recipient filters",
    "docs-trade-bot.html#part-6": "delay resume waiting limits",
    "docs-trade-bot.html#part-7": "discord setup webhook bot channel notifications alerts",
    "docs-rolimons.html#part-1": "ad poster",
    "docs-rolimons.html#part-6": "discord setup webhook bot token channel notifications",
    "docs-rolimons.html#part-7": "discord sender send once start sending schedule interval attachments saved setups webhook",
    "docs-catalog.html#part-1": "install extension chrome setup custom filters sellers",
    "docs-catalog.html#part-2": "export copy download ids",
    "docs-catalog.html#part-6": "firefox chrome companion store compare editions availability",
    "catalog-privacy.html#part-1": "privacy catalog store firefox chrome",
    "docs-troubleshooting.html#part-8": "support contact help",
    "docs-privacy-policy.html#part-1": "privacy policy notice",
    "docs-privacy-policy.html#part-5": "privacy contact request deletion help email",
    "docs-terms.html#part-1": "terms of use age minimum parents guardian teens children",
    "docs-terms.html#part-4": "artwork credits attribution licenses",
    "docs-privacy.html#part-2": "credential sync cookie cookies importer permissions extension",
    "docs-rolimons.html#part-3": "adurite deals free listing scraper snipe public uaid copy item history",
    "docs-rolimons.html#part-5": "adurite helper extension sniper tampermonkey",
    "docs-privacy.html#part-3": "security report",
    "docs-troubleshooting.html#part-1": "help problem error",
    "docs-troubleshooting.html#part-7": "discord not working webhook failed alerts missing notifications disconnected",
    "docs-source.html#part-1": "github source history repository",
    "docs-shortcuts.html#part-1": "ctrld shiftf10 altup altdown reorder arrow keys",
    "docs-shortcuts.html#part-2": "ctrld ctrldrag shiftf10 altup altdown reorder arrow keys f2",
    "docs-shortcuts.html#part-3": "config enter"
  };
  const entries = (rows || []).map(row => ({
    row, guide: normalize(row[1]), title: normalize(row[2]),
    keywords: (topics[row[0]] || "").split(" "), body: normalize(row[3])
  }));
  function filter() {
    const query = search.value.trim();
    const words = normalize(query).split(" ").filter(w => w && !["how", "do", "i", "to", "a", "the", "my"].includes(w));
    function score({guide, title, keywords, body}) {
      let total = keywords.includes("build") && words.includes("build") ? 10 : 0;
      for (const word of words) {
        if (title.split(" ").includes(word)) total += 10;
        else if (guide.split(" ").includes(word)) total += 11;
        else if (keywords.includes(word)) total += 6;
        else if (title.includes(word) || guide.includes(word)) total += 4;
        else if (body.includes(word)) total++;
        else return 0;
      }
      return total;
    }
    const matches = entries.map(entry => ({row: entry.row, rank: score(entry)}))
      .filter(hit => hit.rank).sort((a, b) => b.rank - a.rank).map(hit => hit.row);
    guides.hidden = browse.hidden = Boolean(query && rows);
    results.hidden = !query || !rows;
    results.replaceChildren();
    const explicit64 = words.includes("x64") || (words.includes("64") && words.includes("bit"));
    const explicit32 = words.some(word => ["x86", "x32", "wow64", "curl", "cffi"].includes(word))
      || (words.includes("32") && words.includes("bit"));
    const win32 = !explicit64 && (explicit32 || new URLSearchParams(location.search).get("arch") === "x86");
    for (const [href, guide, section] of matches) {
      const link = document.createElement("a");
      link.href = win32 && /^docs-(install|source)\.html#/.test(href) ? href.replace(".html", ".html?arch=x86") : href;
      link.textContent = section;
      const label = document.createElement("small");
      label.textContent = guide;
      link.append(label);
      results.append(link);
    }
    count.textContent = !rows ? "Search unavailable. Browse the guides below." :
      !query ? "" : matches.length ? matches.length + (matches.length === 1 ? " result" : " results")
        : "No matches. Try “settings” or “serial”.";
  }
  search.oninput = filter;
  search.onkeydown = event => {
    if (event.isComposing) return;
    if (event.key === "Enter") results.querySelector("a")?.click();
    if (event.key === "ArrowDown" && results.firstElementChild) {
      event.preventDefault();
      results.firstElementChild.focus();
    }
  };
  results.onkeydown = event => {
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    event.preventDefault();
    const next = event.key === "ArrowDown" ? event.target.nextElementSibling : event.target.previousElementSibling;
    (next || search).focus();
  };
  let previousFocus;
  document.addEventListener("keydown", event => {
    if (event.defaultPrevented || event.isComposing || viewer.open) return;
    if ((event.ctrlKey || event.metaKey) && !event.altKey && !event.shiftKey && event.key.toLowerCase() === "k") {
      event.preventDefault();
      if (document.activeElement !== search) previousFocus = document.activeElement;
      search.focus();
      search.select();
      return;
    }
    if (event.key !== "Escape") return;
    if (search.value) {
      event.preventDefault();
      search.value = "";
      filter();
      search.focus();
    } else if (previousFocus && document.activeElement === search) {
      previousFocus.focus();
      previousFocus = null;
    } else if (guides.classList.contains("open")) {
      toggle(browse, false);
      browse.focus();
    }
  });
  results.onclick = event => {
    const link = event.target.closest("a");
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault();
    const destination = link.href;
    search.value = "";
    toggle(browse, false);
    filter();
    location.href = destination;
  };
  select(".local-toc").addEventListener("click", event => {
    if (event.target.closest("a")) select(".local-toc").open = false;
  });
  window.addEventListener("pageshow", filter);
  filter();
  const headings = all("article h2");
  const sections = all(".contents a");
  function indicate() {
    const top = select("header").getBoundingClientRect().bottom + 60;
    const positions = headings.map(h => h.getBoundingClientRect().top);
    const target = headings.findIndex(h => "#" + h.id === location.hash);
    const atEnd = scrollY + innerHeight >= document.documentElement.scrollHeight - 2;
    const requested = target >= 0 && positions[target] >= top - 62 && positions[target] < innerHeight;
    const current = atEnd && requested ? target : atEnd ? headings.length - 1 :
      positions.reduce((active, y, i) => y <= top ? i : active, -1);
    sections.forEach((a, i) => {
      if (i === current) a.setAttribute("aria-current", "location");
      else a.removeAttribute("aria-current");
    });
  }
  window.addEventListener("pageshow", indicate);
  window.addEventListener("hashchange", indicate);
  window.addEventListener("resize", indicate);
  let updating = false;
  document.addEventListener("scroll", () => {
    if (updating) return;
    updating = true;
    requestAnimationFrame(() => { indicate(); updating = false; });
  }, { passive: true });
  indicate();
}

// Static hosts serve directory indexes. Explicit filenames also work in a local ZIP.
if (location.protocol === "https:" || location.protocol === "http:") {
  for (const link of all('a[href$="/index.html"]')) {
    const path = link.getAttribute("href");
    if (/^(?:\.\.\/\.\.\/)?(?:market|trades)\/[a-z-]+\/index\.html$/.test(path)) {
      link.setAttribute("href", path.replace(/index\.html$/, ""));
    }
  }
}

// These examples only compare a dated snapshot. They never access an account.
const calculation = select(".calculation");
if (calculation) {
  const slider = calculation.querySelector("#amount");
  const publicOnly = calculation.querySelector("#public-only");
  const number = n => n.toLocaleString("en-US");
  const money = n => "$" + n.toFixed(2);
  function display(amount, total, result) {
    slider.setAttribute("aria-valuetext", amount);
    calculation.querySelector("strong").textContent = amount;
    calculation.querySelector("output b").textContent = total;
    calculation.querySelector("output span").textContent = result;
  }
  function compare() {
    const kind = calculation.dataset.example;
    const n = slider.valueAsNumber;
    if (kind === "adurite-deals") {
      const limit = n * 12000 / 1000;
      display(money(n), "Maximum price " + money(limit),
        publicOnly.checked ? "Public UAID required" : "Any UAID");
    } else if (kind === "trade-alerts") {
      const extra = n * 8000 / 100;
      display(n + "%", "Up to " + number(extra) + " in extras",
        extra >= 4500 ? "The request fits your limit." : "The request exceeds your limit.");
    } else {
      const bundle = 8000 + n;
      const diff = kind === "upgrade-finder" ? bundle - 12000 : 12000 - bundle;
      const difference = diff === 0 ? "Both sides have equal value." :
        "You " + (diff > 0 ? "give " : "get ") + number(Math.abs(diff)) + " more in value.";
      display(number(n), "Two items worth " + number(bundle), difference);
    }
  }
  slider.disabled = false;
  if (publicOnly) {
    publicOnly.closest("label").hidden = false;
    publicOnly.onchange = compare;
  }
  slider.oninput = compare;
  window.addEventListener("pageshow", compare);
  compare();
}
const swap = select(".rotation .swap");
if (swap) {
  const list = select(".rotation ol");
  swap.hidden = false;
  swap.onclick = () => list.prepend(list.lastElementChild);
}
