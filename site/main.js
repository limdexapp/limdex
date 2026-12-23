"use strict";
const select = (selector) => document.querySelector(selector);
const all = (selector) => [...document.querySelectorAll(selector)];
const theme = select("#theme");
function syncTheme() {
  const light = document.documentElement.dataset.theme === "light";
  const next = light ? "dark" : "light";
  theme.setAttribute("aria-label", "Switch to " + next + " theme");
  for (const image of all("[data-theme-image]")) image.src = "assets/" + image.dataset.themeImage + (["popup", "store-export"].includes(image.dataset.themeImage) ? (light ? "-light" : "") : (light ? "-light" : "-dark")) + ".webp";
  for (const shot of all(".shot[data-light-href]")) {
    shot.dataset.darkHref ??= shot.getAttribute("href");
    const src = light ? shot.dataset.lightHref : shot.dataset.darkHref;
    const image = shot.querySelector("img");
    shot.href = src;
    if (image.getAttribute("src") !== src) image.src = src;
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
    navigation.querySelector("summary").focus();
  }
};
function closeOutside(event) {
  if (!navigation.contains(event.target) && !menu.contains(event.target)) toggle(menu, false);
}
document.addEventListener("click", closeOutside);
document.addEventListener("focusin", closeOutside);
document.addEventListener("keydown", event => {
  if (!event.defaultPrevented && event.key === "Escape" && navigation.classList.contains("open")) {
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

// Keep Windows architecture in the URL when relevant and in history while viewing Catalog.
function architectureFromURL() {
  const params = new URLSearchParams(location.search);
  if (params.get("arch") === "x86") return "x86";
  const catalogContext = params.get("product") === "catalog" || ["#catalog", "#get-catalog"].includes(location.hash);
  return catalogContext && history.state?.limdexWindowsArch === "x86" ? "x86" : "x64";
}
function stateWithArchitecture(target) {
  const state = history.state && typeof history.state === "object" ? history.state : {};
  return {...state, limdexWindowsArch: target};
}

// Only the two compiled-in variants can affect commands, filenames or paths.
const architecture = all(".architecture");
if (architecture.length) {
  const links = all("a[href]:not([aria-current]):not([data-build])").filter(a =>
    /^(?:downloads|docs-install|docs-source)\.html(?:\?product=(?:trade-bot|rolimons))?(?:#(?:trades|market|trade-bot|rolimons|build-trade-bot|build-rolimons|part-[14]))?$/.test(a.getAttribute("href"))
  );
  function choose(target) {
    const win32 = target === "x86";
    for (const group of architecture) {
      for (const input of group.querySelectorAll("input")) input.checked = input.value === target;
    }
    for (const link of all("[data-package]")) {
      if (link.dataset.localX86) {
        link.dataset.localX64 ??= link.getAttribute("href");
        link.href = win32 ? link.dataset.localX86 : link.dataset.localX64;
        continue;
      }
      const app = link.dataset.package;
      if (app === "market" || app === "trades") {
        const variant = link.pathname.endsWith("/setup") ? "/setup" : "";
        link.href = "/windows/" + app + (win32 ? "-x86" : "-x64") + variant;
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
      const [path, fragment] = link.dataset.original.split("#");
      const [file, query] = path.split("?");
      const params = new URLSearchParams(query || "");
      if (win32) params.set("arch", "x86");
      const search = params.toString();
      link.href = file + (search ? "?" + search : "") + (fragment ? "#" + fragment : "");
    }
  }
  const restore = () => choose(architectureFromURL());
  for (const group of architecture) {
    group.onchange = event => {
      const target = event.target.value === "x86" ? "x86" : "x64";
      choose(target);
      const url = new URL(location.href);
      if (target === "x86") url.searchParams.set("arch", target);
      else url.searchParams.delete("arch");
      try { history.replaceState(stateWithArchitecture(target), "", url); } catch { /* Some file viewers restrict URL changes. */ }
      window.dispatchEvent(new Event("limdex:architecture"));
    };
  }
  function restoreAfterTraversal() {
    restore();
    // Browsers can restore native radio state after popstate/pageshow.
    setTimeout(restore, 0);
  }
  window.addEventListener("pageshow", restoreAfterTraversal);
  window.addEventListener("popstate", restoreAfterTraversal);
  window.addEventListener("hashchange", restoreAfterTraversal);
  restore();
}

// Keep the ordinary setup link when scripting is unavailable.
const productsMenu = select(".products-menu");
const setup = select(".quick-setup");
const panel = select("#setup-panel");
const trigger = document.createElement("button");
const fallback = setup.querySelector("a");
trigger.type = "button";
trigger.className = "button";
trigger.setAttribute("aria-controls", panel.id);
trigger.append(...fallback.childNodes);
fallback.replaceWith(trigger);
function showSetup(open) {
  panel.hidden = !open;
  for (const area of all("main, footer")) area.inert = open && narrow.matches;
  trigger.setAttribute("aria-expanded", String(open));
  if (open) {
    productsMenu.open = false;
    toggle(menu, false);
    panel.querySelector("a").focus({preventScroll:true});
  }
}
showSetup(false);
narrow.addEventListener("change", () => showSetup(false));
trigger.onclick = () => showSetup(panel.hidden);
panel.addEventListener("click", event => {
  if (event.target.closest("a")) showSetup(false);
});
function dismissPanels(event) {
  if (!setup.contains(event.target) && !panel.hidden) showSetup(false);
  if (!productsMenu.contains(event.target)) productsMenu.open = false;
}
// A first outside touch dismisses the panel without following a link beneath it.
let outsideTouch = false;
document.addEventListener("pointerdown", event => {
  outsideTouch = event.pointerType === "touch" && !panel.hidden && !event.target.closest("header");
}, true);
document.addEventListener("click", event => {
  if (outsideTouch && event.detail && !event.target.closest("header")) {
    event.preventDefault();
    event.stopPropagation();
  }
  outsideTouch = false;
  dismissPanels(event);
}, true);
document.addEventListener("focusin", dismissPanels);
document.addEventListener("keydown", event => {
  if (event.key !== "Escape") return;
  if (!panel.hidden) {
    event.preventDefault();
    showSetup(false);
    trigger.focus();
  } else if (productsMenu.open) {
    event.preventDefault();
    productsMenu.open = false;
    productsMenu.querySelector("summary").focus();
  }
}, true);
window.addEventListener("pageshow", () => {
  showSetup(false);
  productsMenu.open = false;
});

function legacyOffer() {
  const hash = location.hash;
  if (select(".flight") && ["#by-value", "#by-rap"].includes(hash)) {
    location.replace(new URL("trades.html" + hash, location.href));
  }
}
legacyOffer();
window.addEventListener("hashchange", legacyOffer);
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
const field = select(".wave-field");
if (field?.querySelector(".wave-light")) {
  const light = field.querySelector(".wave-light");
  const fine = matchMedia("(hover:hover) and (pointer:fine) and (min-width:861px)");
  let frame, x, y, targetX, targetY;
  function illuminate() {
    x += (targetX - x) * 0.17;
    y += (targetY - y) * 0.17;
    light.style.setProperty("--x", x + "px");
    light.style.setProperty("--y", y + "px");
    frame = Math.hypot(targetX - x, targetY - y) > 0.6 ? requestAnimationFrame(illuminate) : 0;
  }
  function dim() {
    cancelAnimationFrame(frame);
    frame = 0;
    light.classList.remove("lit");
  }
  const main = select("main");
  main.addEventListener("pointermove", event => {
    if (!fine.matches || reduced.matches || event.pointerType !== "mouse") return;
    const rect = field.getBoundingClientRect();
    if (event.clientY < rect.top || event.clientY > rect.bottom) {
      if (light.classList.contains("lit")) dim();
      return;
    }
    targetX = event.clientX - rect.left;
    targetY = event.clientY - rect.top;
    if (!light.classList.contains("lit")) {
      x = targetX;
      y = targetY;
      light.classList.add("lit");
    }
    if (!frame) frame = requestAnimationFrame(illuminate);
  });
  main.addEventListener("pointerleave", dim);
  reduced.addEventListener("change", dim);
  fine.addEventListener("change", dim);

  if (field.classList.contains("wave-banner")) window.addEventListener("scroll", dim, {passive:true});
}

if (select(".flight")) {
  // Measure the untransformed sections, then paint only the app windows.
  // Fragment jumps, keyboard traversal and wheel/touch scrolling stay native.
  const scenes = all(".scene");
  const jumps = all(".jump");
  // Animate deliberate jumps only. Deep links and history restoration stay instant.
  for (const link of jumps) {
    link.addEventListener("click", event => {
      if (reduced.matches || !wide.matches || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      document.documentElement.style.scrollBehavior = "smooth";
      requestAnimationFrame(() => document.documentElement.style.removeProperty("scroll-behavior"));
    });
  }
  const wide = matchMedia("(min-width: 961px) and (min-height: 640px)");
  const bar = select("header");
  let queued = false;
  function paint() {
    queued = false;
    const top = bar.offsetHeight;
    const center = (innerHeight + top) / 2;
    const offsets = scenes.map(scene => {
      const box = scene.getBoundingClientRect();
      return (box.top + box.height / 2 - center) / Math.max(box.height, innerHeight - top);
    });
    const current = offsets.reduce((best, n, i) => Math.abs(n) < Math.abs(offsets[best]) ? i : best, 0);
    jumps.forEach((link, i) => {
      if (i === current) link.setAttribute("aria-current", "location");
      else link.removeAttribute("aria-current");
    });
    scenes.forEach((scene, i) => {
      const body = scene.querySelector(".scene-body");
      const distance = offsets[i];
      const amount = Math.min(1, Math.max(0, (Math.abs(distance) - .08) / .76));
      if (reduced.matches || !wide.matches || !amount) {
        body.style.removeProperty("transform");
        return;
      }
      const t = amount * amount * (3 - 2 * amount);
      const direction = Math.sign(distance);
      body.style.transform = "perspective(1400px) translate3d(" + (t * 4) + "%," +
        (-direction * t * 12) + "%," + (-t * 340) + "px) rotateX(" +
        (direction * t * 12) + "deg) rotateY(" + (-t * 9) + "deg)";
    });
  }
  function schedulePaint() {
    if (queued) return;
    queued = true;
    requestAnimationFrame(paint);
  }
  for (const event of ["scroll", "resize", "pageshow", "focusin", "focusout"]) {
    window.addEventListener(event, schedulePaint, {passive:true});
  }
  reduced.addEventListener("change", schedulePaint);
  if (window.ResizeObserver) new ResizeObserver(schedulePaint).observe(select(".scenes"));
  paint();
}

if (select(".catalog-preview")) {
  // One local sample, with independently adjustable minimums for each metric.
  const minimum = select(".threshold input");
  const matches = all(".matches li").map(row => ({row, metrics:row.dataset.metrics.split(",").map(Number)}));
  const filters = all(".filter-list li").map(item => {
    const button = document.createElement("button");
    button.type = "button";
    button.append(...item.childNodes);
    item.append(button);
    return button;
  });
  let metric = 0;
  function renderSample() {
    const min = Number(minimum.min), max = Number(minimum.max), cutoff = Number(minimum.value);
    const format = n => n.toLocaleString("en-US") + (metric >= 3 ? "%" : "");
    select(".threshold b").textContent = format(cutoff);
    minimum.setAttribute("aria-valuetext", format(cutoff));
    const total = matches.filter(item => item.metrics[metric] >= cutoff).length;
    select("#matches-count").textContent = total + " of " + matches.length + " match";
    for (const {row, metrics} of matches) {
      const value = metrics[metric];
      const pass = value >= cutoff;
      row.toggleAttribute("data-excluded", !pass);
      row.querySelector("b").textContent = format(value);
      row.querySelector(".match").textContent = pass ? "✓" : "–";
      row.querySelector(".match").setAttribute("role", "img");
      row.querySelector(".match").setAttribute("aria-label", pass ? "Matches" : "Excluded");
      row.querySelector("i").style.setProperty("--amount", (value - min) / (max - min));
    }
  }
  function setFilter(index) {
    metric = index;
    filters.forEach((button, i) => button.setAttribute("aria-pressed", String(i === index)));
    const [min, max, step, value] = [
      [0, 800, 10, 400], [0, 600000, 5000, 150000], [0, 1250000, 10000, 500000],
      [0, 5, 0.1, 3], [-25, 0, 0.5, -10]
    ][index];
    const label = "Min " + filters[index].textContent.toLowerCase().replace(" %", "");
    select(".threshold span").textContent = label;
    minimum.setAttribute("aria-label", label);
    Object.assign(minimum, {min, max, step, value});
    renderSample();
  }
  filters.forEach((button, index) => { button.onclick = () => setFilter(index); });
  minimum.oninput = renderSample;
  select(".threshold").hidden = false;
  setFilter(0);

}

// Mobile edits use the same recording and timebase as the full desktop view.
// Each cut specifies seconds, center x/y and crop width in source pixels.
// Omit the crop to show the full window, e.g. for a batch of results.
const filterCuts = [
  [0,255,301,484], [1.98,877,461,362], [5.35,470,312,423], [7.55]
];
const dealCuts = [
  [0,295,239,540], [2.3,453,265,791], [3.65,309,488,505],
  [6.95,744,495,517], [8.48,310,530,515], [9.58,945,564,510], [11.96,330,563,554]
];
function exportCuts(trades) {
  // The Trades recording has an 80 × 20 inset around the browser window.
  const x = trades ? 80 : 0;
  const y = trades ? 20 : 0;
  const cuts = filterCuts.map(([time, cx, cy, width]) =>
    width ? [time * .67, cx + x, cy + y, width] : [time * .67]);
  cuts.push([6.34,1030 + x,183 + y,trades ? 620 : 576]);
  return cuts.concat((trades ? [
    [0,1175,154,498], [1.7,798,473,641], [4.28,967,710,509],
    [5.1], [6.7,715,430,650], [10.76,334,178,700]
  ] : dealCuts).map(([time, ...crop]) => [9.53 + time * .89, ...crop]));
}
const phoneCuts = {
  "catalog-filters": filterCuts,
  "catalog-trades": exportCuts(true),
  "catalog-market": exportCuts(false),
  "trade-send": [
    [0], [1.94,1191,175,488], [5.52,802,656,547], [7.56,995,709,514],
    [8.84], [9.85,1150,707,648], [11.35,267,234,520],
    [13.02,1148,696,693], [14.46,258,227,506], [17.95], [19.63,256,189,490]
  ],
  "trade-down": [[0,428,223,577], [1.69,716,430,679], [4.66], [5.58,355,207,723]],
  "trade-up": [[0,332,114,551], [1.45], [2.2,1193,718,496], [3.25], [4.21,355,207,723]],
  "trade-custom": [
    [0,381,120,587], [1.94,244,721,487], [2.97,464,426,656], [7.2,871,399,555],
    [8.3,377,495,509], [11.22,1132,641,502], [12.17,273,165,550]
  ],
  "trade-inventory": [[0,509,137,516], [2.01,1190,123,490], [3.36,326,291,641]],
  "market-post": [
    [0,364,194,563], [.92,557,578,764], [2.95,877,325,609], [4.2,307,595,476], [7.36],
    [9.03,854,197,490], [10.28,557,578,764], [12.15,877,325,609],
    [13.43,307,595,476], [16.6], [18.95,996,689,459], [20.23,295,683,492]
  ],
  "market-alert": [
    [0,269,137,459], [2.08,902,225,585], [3.15,297,430,478],
    [6.98,632,200,534], [12.86,864,375,872], [14.29,310,574,536]
  ],
  "market-deals": dealCuts,
  "market-discord": [[0,276,167,571], [8.89,794,284,511], [14.66,248,93,467]]
};

function framePhoneVideo(walk, video) {
  const cuts = phoneCuts[walk.querySelector("img").dataset.themeImage];
  if (!cuts) return;
  let previous;
  function frame() {
    const cut = cuts.findLast(([time]) => time <= video.currentTime);
    if (cut === previous || !video.videoWidth) return;
    previous = cut;
    const [, x, y, width] = cut;
    if (!width) {
      video.style.removeProperty("--shot");
      return;
    }
    const scale = video.videoWidth / width;
    const offset = (center, size) => Math.min(0, Math.max(1 - scale, .5 - center * scale / size)) * 100;
    const dx = offset(x, video.videoWidth);
    const dy = offset(y, video.videoHeight);
    video.style.setProperty("--shot", "translate(" + dx + "%," + dy + "%) scale(" + scale + ")");
  }
  video.addEventListener("playing", frame);
  video.addEventListener("timeupdate", frame);
  video.addEventListener("seeked", frame);
}

// Keep the poster visible until the selected recording actually plays. Only
// one walkthrough decodes at a time, even when two chapters share the screen.
const walks = all(".walk");
if (walks.length) {
  const header = select("header");
  let active = null;
  function updateWalk() {
    const top = Math.max(0, header.getBoundingClientRect().bottom);
    const center = (innerHeight + top) / 2;
    let next = null;
    let nearest = Infinity;
    if (!reduced.matches && !navigator.connection?.saveData && !document.hidden) {
      for (const walk of walks) {
        const rect = walk.getBoundingClientRect();
        const height = Math.min(rect.bottom, innerHeight) - Math.max(top, rect.top);
        const distance = Math.abs(rect.top + rect.height / 2 - center);
        if (height >= Math.min(rect.height, innerHeight - top) * .35 && distance < nearest) {
          nearest = distance;
          next = walk;
        }
      }
    }
    if (active && active !== next) {
      active.querySelector("video").pause();
      active.classList.remove("playing");
    }
    active = next;
    if (!active) return;
    const video = active.querySelector("video");
    const mode = document.documentElement.dataset.theme;
    if (video.dataset.mode !== mode) {
      active.classList.remove("playing");
      video.dataset.mode = mode;
      video.muted = true;
      video.src = active.dataset[mode + "Src"];
    }
    if (video.paused && !video.error) video.play().catch(() => {});
  }
  let scheduled = false;
  function scheduleWalk() {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(() => {
      scheduled = false;
      updateWalk();
    });
  }
  for (const event of ["scroll", "resize", "pageshow"]) {
    window.addEventListener(event, scheduleWalk, {passive:true});
  }
  for (const walk of walks) {
    const video = walk.querySelector("video");
    framePhoneVideo(walk, video);
    video.onplaying = () => {
      if (active === walk) walk.classList.add("playing");
      else video.pause();
    };
    video.onerror = () => walk.classList.remove("playing");
  }
  updateWalk();
  reduced.addEventListener("change", updateWalk);
  document.addEventListener("visibilitychange", updateWalk);
  new MutationObserver(updateWalk).observe(document.documentElement, {attributes:true, attributeFilter:["data-theme"]});
}

// A product-specific setup link keeps the relevant build choice in view.
const installProduct = new URLSearchParams(location.search).get("product");
if (["trade-bot", "rolimons"].includes(installProduct)) {
  for (const choice of all("[data-install-product]")) choice.hidden = choice.dataset.installProduct !== installProduct;
  for (const separator of all("[data-install-separator], [data-install-generic]")) separator.hidden = true;
  for (const item of all("[data-install-next-product]")) item.hidden = item.dataset.installNextProduct !== installProduct;
}
function updateInstallNextArchitecture() {
  for (const link of all("a[data-install-next-product]")) {
    const url = new URL(link.getAttribute("href"), location.href);
    if (architectureFromURL() === "x86") url.searchParams.set("arch", "x86");
    else url.searchParams.delete("arch");
    link.href = url.href;
  }
}
if (all("[data-install-next-product]").length) {
  updateInstallNextArchitecture();
  addEventListener("limdex:architecture", updateInstallNextArchitecture);
}

// Downloads keeps its product fragments usable without JavaScript.
const tabs = all('.download-tabs [role="tab"]');
if (tabs.length) {
  // Keep public fragments separate from the panel IDs used by the release Worker.
  const fragments = new Map(tabs.map(tab => [tab.getAttribute("aria-controls"), tab.hash]));
  const fragment = tab => fragments.get(tab.getAttribute("aria-controls"));
  const matchesPanel = key => location.hash === fragments.get(key) || location.hash === "#" + key ||
    (key === "catalog" && location.hash === "#catalog-setup");
  const helpers = select("details.helpers");
  const helperLink = select("[data-extensions-link]");
  const catalogLink = select("[data-catalog-link]");
  const builds = all(".release").filter(panel => panel.querySelector(".build-script")).map(panel => {
    const link = panel.querySelector("[data-build]");
    const content = panel.querySelector(".build-panel");
    return {link, panel, content, summary: content.querySelector("[data-build-heading]"), key: panel.id};
  });
  let previousTransition = history.state?.limdexFocusTransition;
  let previousEntry = history.state?.limdexFocusEntry;
  let previousBuildKey = builds.find(item => location.hash === "#build-" + item.key)?.key;
  let entryCounter = 0;
  const newEntry = () => `${Date.now()}-${++entryCounter}`;
  function focusTarget(element) {
    element.scrollIntoView({ block: "center" });
    element.focus({ preventScroll: true });
  }
  function productURL(key, helper = false) {
    const target = architectureFromURL();
    const url = new URL(location.href);
    if (helper) url.searchParams.set("product", key);
    else url.searchParams.delete("product");
    if (key === "catalog" || target !== "x86") url.searchParams.delete("arch");
    else url.searchParams.set("arch", "x86");
    url.hash = helper ? "extensions" : fragments.get(key);
    return url;
  }
  function buildURL(key) {
    const url = productURL(key);
    url.hash = "build-" + key;
    return url;
  }
  function show(tab) {
    const key = tab.getAttribute("aria-controls");
    select(".bar .button").href = fragment(tab);
    for (const item of tabs) {
      const current = item === tab;
      item.tabIndex = current ? 0 : -1;
      item.setAttribute("aria-selected", String(current));
      const panel = document.getElementById(item.getAttribute("aria-controls"));
      panel.setAttribute("role", "tabpanel");
      panel.hidden = !current;
      item.href = productURL(item.getAttribute("aria-controls")).href;
    }
    helperLink.href = productURL(key, true).href;
    catalogLink.href = productURL("catalog").href;
    catalogLink.hidden = key === "catalog";
    // The standalone extension needs no Windows add-ons. Keep direct helper links usable.
    helpers.hidden = key === "catalog" && !["#extensions", "#extensions-heading", "#credential-sync", "#adurite-helper"].includes(location.hash);
    for (const build of builds) {
      const open = location.hash === "#build-" + build.key && key === build.key;
      if (build.link) {
        build.link.href = (open ? productURL(build.key) : buildURL(build.key)).href;
        build.link.setAttribute("aria-controls", build.content.id);
        build.link.setAttribute("aria-expanded", String(open));
        const label = build.link.querySelector("[data-build-label]");
        if (label) {
          const hosted = build.panel.querySelector("[data-package]");
          label.textContent = hosted ? (open ? "Hide build steps" : "Build from source")
            : (open ? "Hide Windows build steps" : "Show Windows build steps");
        }
      }
      build.content.hidden = !open;
      const context = build.content.querySelector(".build-context");
      const transition = history.state?.limdexFocusTransition;
      const overview = build.panel.querySelector("[data-build-overview]");
      if (context) context.hidden = !!overview && open && transition?.shortcut === "build" && transition.shortcutKey === build.key;
      if (overview) overview.hidden = open && !context.hidden;
    }
  }
  function restore() {
    helpers.open = history.state?.limdexHelpersOpen ?? true;
    const build = builds.find(item => location.hash === "#build-" + item.key);
    if (build) {
      show(select("#get-" + build.key));
      return;
    }
    if (["#extensions", "#extensions-heading", "#credential-sync", "#adurite-helper"].includes(location.hash)) {
      const key = new URLSearchParams(location.search).get("product");
      const selected = tabs.find(tab => tab.getAttribute("aria-controls") === key);
      show(selected || (location.hash === "#adurite-helper" ? select("#get-rolimons") : tabs[0]));
      return;
    }
    show(tabs.find(tab => matchesPanel(tab.getAttribute("aria-controls")) || "#" + tab.id === location.hash) || tabs[0]);
  }
  function navigate(url, tab, shortcut, shortcutKey, helperState = helpers.open) {
    const target = architectureFromURL();
    if (location.href !== url.href) {
      history.replaceState({...history.state, limdexHelpersOpen: helpers.open}, "", location.href);
      const state = {...stateWithArchitecture(target), limdexHelpersOpen: helperState};
      if (shortcut && !state.limdexFocusEntry) {
        state.limdexFocusEntry = newEntry();
        history.replaceState({...history.state, limdexFocusEntry: state.limdexFocusEntry}, "", location.href);
      }
      const fromEntry = state.limdexFocusEntry;
      delete state.limdexFocusTransition;
      state.limdexFocusEntry = newEntry();
      if (shortcut) state.limdexFocusTransition = { fromEntry, shortcut, shortcutKey };
      history.pushState(state, "", url);
    }
    previousTransition = history.state?.limdexFocusTransition;
    previousEntry = history.state?.limdexFocusEntry;
    previousBuildKey = builds.find(item => location.hash === "#build-" + item.key)?.key;
    if (tab) show(tab);
  }
  for (const build of builds) {
    if (build.link) build.link.onclick = event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const selected = select("#get-" + build.key);
      if (!build.content.hidden) {
        navigate(productURL(build.key), selected, "close-build-action", build.key);
        focusTarget(build.link);
      } else {
        navigate(buildURL(build.key), selected, "build", build.key);
        resetCommand(build.content.querySelector(".command"));
        focusTarget(build.summary);
      }
    };

  }
  for (const [index, item] of tabs.entries()) {
    item.onclick = event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      navigate(productURL(item.getAttribute("aria-controls")), item);
    };
    item.onkeydown = event => {
      if (event.ctrlKey || event.altKey || event.metaKey) return;
      if (event.key === " ") { event.preventDefault(); item.click(); return; }
      const offsets = { ArrowRight: 1, ArrowLeft: -1 };
      const n = event.key === "Home" ? 0 : event.key === "End" ? tabs.length - 1 :
        (index + offsets[event.key] + tabs.length) % tabs.length;
      if (tabs[n]) { event.preventDefault(); tabs[n].focus(); tabs[n].click(); }
    };
  }
  function restoreAfterTraversal() {
    restore();
    setTimeout(restore, 0);
  }
  window.addEventListener("pageshow", () => {
    restoreAfterTraversal();
    const closed = history.state?.limdexFocusTransition;
    const build = builds.find(item => location.hash === "#build-" + item.key ||
      (["close-build", "close-build-action"].includes(closed?.shortcut) && closed.shortcutKey === item.key && matchesPanel(item.key)));
    const destination = location.href;
    const target = closed?.shortcut === "close-build-action" ? (build?.link || build?.summary) : build?.summary;
    if (target) setTimeout(() => { if (location.href === destination) focusTarget(target); }, 0);
  });
  window.addEventListener("popstate", () => {
    const next = history.state?.limdexFocusTransition;
    const nextEntry = history.state?.limdexFocusEntry;
    const back = previousTransition?.fromEntry && previousTransition.fromEntry === nextEntry;
    const forward = next?.fromEntry && next.fromEntry === previousEntry;
    const currentBuild = builds.find(item => location.hash === "#build-" + item.key);
    restoreAfterTraversal();
    if (back || forward) {
      const transition = back ? previousTransition : next;
      const build = builds.find(item => item.key === transition.shortcutKey);
      const element = transition.shortcut === "extensions" ?
        (back || !helpers.open ? helperLink : select("#extensions-heading")) :
        transition.shortcut === "catalog" ? (back ? catalogLink : select("#get-catalog")) :
        transition.shortcut === "build" ? (back ? (build?.link || build?.summary) : build?.summary) :
        transition.shortcut === "close-build-action" ? (back ? build?.summary : (build?.link || build?.summary)) : build?.summary;
      const destination = location.href;
      setTimeout(() => { if (element && location.href === destination && history.state?.limdexFocusEntry === nextEntry) focusTarget(element); }, 0);
    } else if (currentBuild || previousBuildKey) {
      const element = currentBuild?.summary || tabs.find(tab => tab.getAttribute("aria-selected") === "true");
      const destination = location.href;
      setTimeout(() => { if (element && location.href === destination && history.state?.limdexFocusEntry === nextEntry) focusTarget(element); }, 0);
    }
    previousTransition = next;
    previousEntry = nextEntry;
    previousBuildKey = currentBuild?.key;
  });
  window.addEventListener("hashchange", () => {
    restoreAfterTraversal();
    previousTransition = history.state?.limdexFocusTransition;
    previousEntry = history.state?.limdexFocusEntry;
    previousBuildKey = builds.find(item => location.hash === "#build-" + item.key)?.key;
  });
  window.addEventListener("limdex:architecture", () => {
    previousTransition = history.state?.limdexFocusTransition;
    previousEntry = history.state?.limdexFocusEntry;
    previousBuildKey = builds.find(item => location.hash === "#build-" + item.key)?.key;
    show(tabs.find(item => item.getAttribute("aria-selected") === "true") || tabs[0]);
  });
  helperLink.addEventListener("click", event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const tab = tabs.find(item => item.getAttribute("aria-selected") === "true") || tabs[0];
    navigate(productURL(tab.getAttribute("aria-controls"), true), tab, "extensions", undefined, true);
    helpers.open = true;
    focusTarget(select("#extensions-heading"));
  });
  catalogLink.onclick = event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const tab = select("#get-catalog");
    navigate(productURL("catalog"), tab, "catalog");
    focusTarget(tab);
  };
  helpers.addEventListener("toggle", () => {
    // A closed disclosure should also stay closed when its URL is bookmarked.
    const leaving = !helpers.open && ["#extensions", "#extensions-heading", "#credential-sync", "#adurite-helper"].includes(location.hash);
    const current = tabs.find(tab => tab.getAttribute("aria-selected") === "true");
    const url = leaving && current ? productURL(current.getAttribute("aria-controls")) : location.href;
    history.replaceState({...history.state, limdexHelpersOpen: helpers.open}, "", url);
  });
  window.addEventListener("pagehide", () => {
    history.replaceState({...history.state, limdexHelpersOpen: helpers.open}, "", location.href);
  });
  restore();
}

// Reveal a targeted example inside a native disclosure.
function revealFragment() {
  const target = document.getElementById(location.hash.slice(1));
  for (let node = target?.parentElement; node; node = node.parentElement) {
    if (node.tagName === "DETAILS" && !(node.matches(".helpers") && history.state?.limdexHelpersOpen === false)) node.open = true;
  }
}
function focusConnection() {
  if (location.hash !== "#market-connections") return;
  requestAnimationFrame(() => {
    if (location.hash !== "#market-connections") return;
    const summary = document.getElementById("market-connections")?.closest("details")?.querySelector("summary");
    if (summary) {
      summary.scrollIntoView({block: "center"});
      summary.focus({preventScroll: true});
    }
  });
}
for (const event of ["pageshow", "hashchange", "popstate"]) {
  window.addEventListener(event, () => { revealFragment(); focusConnection(); });
}
revealFragment();

// Anchor destinations remain usable if the dialog API is unavailable.
const viewer = select("#viewer");
if (viewer.showModal) {
  const canvas = select(".canvas");
  let activeShot, openedAt, viewerMode, openedSize;
  const cue = select(".viewer-cue");
  // The main scroll region still handles keyboard navigation. A miniature of
  // this same picture lets a touch user cross the whole window in one tap.
  const overview = document.createElement("div");
  overview.className = "viewer-map";
  overview.setAttribute("aria-hidden", "true");
  const frame = document.createElement("span");
  overview.append(frame);
  viewer.append(overview);
  function markViewport() {
    if (!viewer.open || !overview.clientWidth) return;
    const {scrollLeft, scrollTop, scrollWidth, scrollHeight, clientWidth, clientHeight} = canvas;
    frame.style.left = 100 * scrollLeft / scrollWidth + "%";
    frame.style.top = 100 * scrollTop / scrollHeight + "%";
    frame.style.width = 100 * clientWidth / scrollWidth + "%";
    frame.style.height = 100 * clientHeight / scrollHeight + "%";
  }
  canvas.addEventListener("scroll", markViewport, {passive:true});
  if (window.ResizeObserver) new ResizeObserver(markViewport).observe(canvas);
  function locate(event) {
    const rect = overview.getBoundingClientRect();
    canvas.scrollTo(canvas.scrollWidth * (event.clientX - rect.left) / rect.width - canvas.clientWidth / 2,
      canvas.scrollHeight * (event.clientY - rect.top) / rect.height - canvas.clientHeight / 2);
    markViewport();
  }
  overview.onpointerdown = event => {
    if (!event.isPrimary || event.button !== 0) return;
    overview.setPointerCapture(event.pointerId);
    locate(event);
  };
  overview.onpointermove = event => {
    if (overview.hasPointerCapture(event.pointerId)) locate(event);
  };
  // Keep native touch scrolling and keyboard movement. Mouse users can drag
  // the unscaled image without triggering a browser file drag.
  canvas.onpointerdown = event => {
    if (event.pointerType !== "mouse" || event.button !== 0 ||
        !event.target.matches("img:not(.viewer-fit)")) return;
    const x = event.clientX + canvas.scrollLeft;
    const y = event.clientY + canvas.scrollTop;
    canvas.setPointerCapture(event.pointerId);
    canvas.onpointermove = move => {
      if (move.pointerId === event.pointerId) canvas.scrollTo(x - move.clientX, y - move.clientY);
    };
  };
  canvas.onlostpointercapture = event => {
    if (event.pointerType === "mouse") canvas.onpointermove = null;
  };
  function syncCue() {
    cue.hidden = !viewer.open || !(canvas.scrollWidth > canvas.clientWidth + 2 ||
      canvas.scrollHeight > canvas.clientHeight + 2);
  }
  function layoutViewer(image, point) {
    if (!viewer.open || !canvas.contains(image) || !image.naturalWidth || !activeShot) return;
    const inline = activeShot.querySelector("img").getBoundingClientRect().width;
    const maxWidth = Math.max(1, document.documentElement.clientWidth * 0.94 - 2);
    const maxHeight = Math.max(1, window.innerHeight * 0.94 - 92);
    const fit = Math.min(1, maxWidth / image.naturalWidth, maxHeight / image.naturalHeight);
    const fittedWidth = image.naturalWidth * fit;
    const nextMode = fit >= 0.999 || fittedWidth >= inline * 1.20 ? "fit" : "native";
    image.classList.toggle("viewer-fit", nextMode === "fit");
    if (viewerMode !== nextMode) {
      viewerMode = nextMode;
      if (nextMode === "fit") canvas.scrollTo(0, 0);
      else if (point) {
        canvas.scrollTo(image.clientWidth * point.x - canvas.clientWidth / 2,
          image.clientHeight * point.y - canvas.clientHeight / 2);
      } else if (matchMedia("(max-width: 700px)").matches) {
        if (activeShot.classList.contains("trades-inventory")) canvas.scrollTo(0, 0);
        else if (activeShot.classList.contains("market-wanted")) canvas.scrollTo(Math.round(image.naturalWidth * 0.5), 80);
        else if (image.naturalWidth === 1424) canvas.scrollTo(Math.round(image.naturalWidth * 0.13), Math.round(image.naturalHeight * 0.25));
        else if (image.naturalWidth === 1264) canvas.scrollTo(Math.round(image.naturalWidth * 0.08), Math.round(image.naturalHeight * 0.2));
        else canvas.scrollTo(0, 0);
      } else {
        canvas.scrollTo(Math.max(0, Math.round((image.naturalWidth - canvas.clientWidth) / 2)),
          Math.max(0, Math.round((image.naturalHeight - canvas.clientHeight) / 2)));
      }
    }
    syncCue();
    markViewport();
  }
  for (const shot of all(".shot")) {
    shot.onclick = event => {
      if (event.ctrlKey || event.shiftKey || event.altKey || event.metaKey) return;
      event.preventDefault();
      activeShot = shot;
      openedAt = location.href;
      viewerMode = null;
      openedSize = [window.innerWidth, window.innerHeight];
      const preview = shot.querySelector("img");
      const rect = preview.getBoundingClientRect();
      // A tap picks the detail to inspect. Keyboard activation starts at the subject.
      const point = event.detail && event.target === preview && rect.width && rect.height
        ? {x: (event.clientX - rect.left) / rect.width, y: (event.clientY - rect.top) / rect.height}
        : null;
      overview.style.aspectRatio = preview.naturalWidth && preview.naturalHeight
        ? preview.naturalWidth + " / " + preview.naturalHeight : "";
      const image = new Image();
      image.draggable = false;
      image.alt = shot.dataset.description;
      image.onerror = () => {
        if (!viewer.open || !canvas.contains(image)) return;
        canvas.textContent = "Image unavailable. Reload the page. For a local copy, check the assets folder.";
        syncCue();
      };
      image.onload = () => {
        if (!viewer.open || !canvas.contains(image)) return;
        overview.style.aspectRatio = image.naturalWidth + " / " + image.naturalHeight;
        overview.style.backgroundImage = 'url("' + image.currentSrc + '")';
        layoutViewer(image, point);
      };
      select("#view-label").textContent = shot.dataset.title;
      canvas.replaceChildren(image);
      cue.hidden = true;
      viewer.setAttribute("aria-label", shot.dataset.title);
      viewer.showModal();
      image.src = preview.currentSrc || preview.src;
    };
  }
  function dismissStaleViewer(event) {
    requestAnimationFrame(() => {
      if (!viewer.open || !activeShot || (openedAt === location.href && !event.persisted)) return;
      viewer.close();
    });
  }
  for (const event of ["popstate", "hashchange", "pageshow"]) window.addEventListener(event, dismissStaleViewer);
  window.addEventListener("resize", () => {
    if (viewer.open) requestAnimationFrame(() => layoutViewer(canvas.querySelector("img")));
  });
  const closeButton = select("#close");
  closeButton.onclick = () => viewer.close();
  // A fast pan can suppress the following click even when the tap reaches Close.
  let tap;
  closeButton.addEventListener("touchstart", event => {
    tap = event.touches.length === 1 ? event.touches[0] : null;
  }, { passive: true });
  for (const type of ["touchcancel", "touchmove"]) {
    closeButton.addEventListener(type, () => { tap = null; }, { passive: true });
  }
  closeButton.addEventListener("touchend", event => {
    const end = event.changedTouches[0];
    if (!tap || event.touches.length || !event.cancelable || !end || tap.identifier !== end.identifier) return;
    if (Math.hypot(end.clientX - tap.clientX, end.clientY - tap.clientY) > 10 ||
        !closeButton.contains(document.elementFromPoint(end.clientX, end.clientY))) return;
    event.preventDefault();
    viewer.close();
  }, { passive: false });
  viewer.onclick = event => { if (event.target === viewer) viewer.close(); };
  viewer.onclose = () => {
    // A queued close event can arrive after the next screenshot has opened.
    if (!viewer.open) {
      canvas.replaceChildren();
      overview.style.backgroundImage = "";
      overview.style.aspectRatio = "";
      cue.hidden = true;
      // Resizing the page while the dialog is open can move its restored focus
      // outside the viewport. Leave an already visible trigger in place.
      if (openedSize && (openedSize[0] !== window.innerWidth || openedSize[1] !== window.innerHeight) &&
          activeShot && document.activeElement === activeShot) {
        const bounds = activeShot.getBoundingClientRect();
        const header = select("header");
        const top = getComputedStyle(header).position === "sticky" ? Math.max(0, header.getBoundingClientRect().bottom) : 0;
        if (bounds.top < top || bounds.bottom > window.innerHeight) activeShot.scrollIntoView({block: "nearest"});
      }
    }
  };
}

// A download starts a local file transfer. Chrome still requires manual setup.
for (const link of all("a[download][data-guide]")) {
  link.addEventListener("click", event => {
    if (event.defaultPrevented || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
    const guide = document.getElementById(link.dataset.guide);
    guide.open = true;
    guide.querySelector("summary").focus({preventScroll: true});
    guide.scrollIntoView({block: "start"});
  });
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
      button.textContent = matchMedia("(max-width: 700px), (hover: none), (pointer: coarse)").matches ? "Copy selected text" : "Press Ctrl+C";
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
    "docs-install.html#part-1": "download checksum hash sha256 setup system type arm architecture",
    "docs-source.html#part-4": "x32 x86 x64 wow64 32 64 bit build",
    "docs-trade-bot.html#part-1": "upgrade downgrade finder paste ids",
    "docs-trade-bot.html#part-3": "copy protection serial blacklist exclude",
    "docs-trade-bot.html#part-5": "quota recipient filters",
    "docs-trade-bot.html#part-4": "mass send bulk trade sender",
    "docs-trade-bot.html#part-6": "delay resume waiting limits",
    "docs-trade-bot.html#part-7": "discord setup webhook bot channel notifications alerts",
    "docs-rolimons.html#part-1": "ad poster auto post",
    "docs-rolimons.html#part-6": "discord setup webhook bot token channel notifications",
    "docs-rolimons.html#part-7": "discord sender message attachments saved setups",
    "docs-catalog.html#part-1": "install extension chrome firefox setup",
    "docs-catalog.html#part-2": "custom filters sellers owners total copies hoarded upmark export copy download ids",
    "docs-catalog.html#part-3": "stage staging send market connector connect native messaging",
    "docs-catalog.html#part-6": "firefox chrome web store availability settings editions",
    "catalog-privacy.html#part-1": "privacy catalog store firefox chrome",
    "docs-troubleshooting.html#part-8": "support contact help",
    "docs-privacy-policy.html#part-1": "privacy policy notice",
    "docs-privacy-policy.html#part-5": "privacy contact request deletion help email",
    "docs-terms.html#part-1": "terms of use age minimum parents guardian teens children",
    "docs-terms.html#part-4": "artwork license notice",
    "docs-privacy.html#part-2": "credential sync cookie cookies importer permissions extension",
    "docs-rolimons.html#part-3": "adurite deals free listing scraper snipe public uaid copy item history",
    "docs-rolimons.html#part-5": "adurite helper extension match listing price highlight",
    "docs-privacy.html#part-3": "security report",
    "docs-troubleshooting.html#part-1": "help problem error blank window black white startup launch open older install previous settings",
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
        else if (word.length > 3 && (title.includes(word) || guide.includes(word))) total += 4;
        else if (body.split(" ").includes(word) || (word.length > 3 && body.includes(word))) total++;
        else return 0;
      }
      if (words.length > 1 && words.every(word => keywords.includes(word))) total += 3;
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
    for (const [href, guide, section, body] of matches) {
      const link = document.createElement("a");
      link.href = win32 && /^docs-(install|source)\.html#/.test(href) ? href.replace(".html", ".html?arch=x86") : href;
      link.textContent = section;
      const label = document.createElement("small");
      label.textContent = guide;
      link.append(label);
      const lower = body.toLowerCase();
      const position = words.map(word => lower.search(new RegExp(word.length <= 3 ? "\\b" + word + "\\b" : word))).find(index => index >= 0);
      if (position !== undefined) {
        const boundary = Math.max(...[". ", "? ", "! ", "; "].map(mark => body.lastIndexOf(mark, position)));
        let start = boundary >= position - 48 ? boundary + 2 : Math.max(0, position - 36);
        if (start && !/\s/.test(body[start - 1])) {
          const nextSpace = body.indexOf(" ", start);
          start = nextSpace >= 0 && nextSpace < position ? nextSpace + 1 : body.lastIndexOf(" ", position) + 1;
        }
        let end = Math.min(body.length, position + 54);
        if (end < body.length && !/\s/.test(body[end])) {
          const previousSpace = body.lastIndexOf(" ", end);
          if (previousSpace > position) end = previousSpace;
        }
        const snippet = document.createElement("span");
        snippet.className = "search-snippet";
        snippet.textContent = (start ? "\u2026" : "") + body.slice(start, end).trim() + (end < body.length ? "\u2026" : "");
        link.append(snippet);
      }
      results.append(link);
    }
    if (query && rows && !matches.length) {
      const help = document.createElement("a");
      help.href = "docs-troubleshooting.html";
      help.textContent = "Browse troubleshooting";
      if (location.pathname.endsWith("/docs-troubleshooting.html")) help.dataset.clearTroubleshooting = "true";
      results.append(help);
    }
    count.textContent = !rows ? "Search unavailable. Browse the guides." :
      !query ? "" : !words.length ? "Enter a topic like “ads” or “serial”." : matches.length ? matches.length + (matches.length === 1 ? " result" : " results")
        : "No matches. Try “settings” or “serial”.";
  }
  // Keep a followed search on its own history entry, out of URLs and shared storage.
  function saveSearch(value) {
    try { history.replaceState({...history.state, limdexSearch: value}, ""); }
    catch { /* Navigation still works in restrictive file viewers. */ }
  }
  function updateSearch() {
    if (history.state?.limdexSearch) saveSearch(null);
    filter();
  }
  function restoreSearch() {
    const saved = history.state?.limdexSearch;
    search.value = saved?.query || "";
    filter();
    if (!saved) return;
    const match = Array.from(results.children).find(link => link.getAttribute("href") === saved.href);
    if (match) requestAnimationFrame(() => {
      if (!match.isConnected) return;
      match.focus({preventScroll: true});
      match.scrollIntoView({block: "nearest"});
    });
  }
  search.oninput = updateSearch;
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
      updateSearch();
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
    if (!link.dataset.clearTroubleshooting && destination !== location.href) {
      saveSearch({query: search.value, href: link.getAttribute("href")});
    } else if (history.state?.limdexSearch) saveSearch(null);
    search.value = "";
    toggle(browse, false);
    filter();
    if (link.dataset.clearTroubleshooting) {
      const heading = select("article h1");
      heading.tabIndex = -1;
      heading.scrollIntoView({block: "start"});
      heading.focus({preventScroll: true});
      return;
    }
    location.href = destination;
  };
  select(".local-toc").addEventListener("click", event => {
    if (event.target.closest("a")) select(".local-toc").open = false;
  });
  window.addEventListener("pageshow", restoreSearch);
  window.addEventListener("popstate", restoreSearch);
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

let highlightedFragment;
let fragmentTimer;
function focusGuideFragment() {
  const target = document.getElementById(location.hash.slice(1));
  if (highlightedFragment) highlightedFragment.classList.remove("is-fragment-highlight");
  clearTimeout(fragmentTimer);
  highlightedFragment = null;
  if (!target?.hasAttribute("data-fragment-focus")) return;
  target.focus({ preventScroll: true });
  target.scrollIntoView({ block: "start", behavior: "instant" });
  target.classList.add("is-fragment-highlight");
  highlightedFragment = target;
  fragmentTimer = setTimeout(() => target.classList.remove("is-fragment-highlight"), 2200);
}

if (select("[data-fragment-focus]")) {
  window.addEventListener("pageshow", focusGuideFragment);
  window.addEventListener("hashchange", focusGuideFragment);
}
