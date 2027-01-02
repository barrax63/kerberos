// SPDX-License-Identifier: AGPL-3.0-or-later
"use strict";
(() => {
  const BRAND = "Kerberos";
  // Im Code stehen deutsche Texte, en.js uebersetzt sie: tr`Noch ${n} Anrufe` sucht "Noch {0} Anrufe"
  const TEXTS = window.KERBEROS_TEXTS || {}, LOCALE = window.KERBEROS_TEXTS ? "en-GB" : "de-DE";
  const tr = (parts, ...values) => {
    const key = typeof parts === "string" ? parts : parts.reduce((text, part, i) => `${text}{${i - 1}}${part}`);
    return (TEXTS[key] ?? key).replace(/\{(\d)\}/g, (all, i) => i in values ? values[i] : all);
  };
  // Wer eine geaenderte Fassung betreibt, muss hier auf deren Quelltext zeigen (AGPL, Abschnitt 13)
  const SOURCE = "https://github.com/barrax63/kerberos";
  const NAMES = { whitelist: "Whitelist", blacklist: "Blacklist", unbekannt: tr`Keine Liste` };
  const ICONS = {
    home: "M3 11l9-7 9 7M5.5 9.500V20h13V9.500M10 20v-6h4v6",
    live: "M3 12h3.500l2.500-7 5 14 2.500-7H21",
    calls: "M8 4H5a1.500 1.500 0 0 0-1.500 1.600C4 14 10 20 18.400 20.500A1.500 1.500 0 0 0 20 19v-3l-4-1.500-1.800 2A12 12 0 0 1 8 10l2-1.800z",
    lists: "M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01",
    mic: "M12 3a3 3 0 0 1 3 3v5a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3zM5.500 11a6.500 6.500 0 0 0 13 0M12 17.500V21",
    logout: "M14 4H5v16h9M10 12h11M17.500 8.500L21 12l-3.500 3.500",
    admin: "M12 9a3 3 0 1 1 0 6 3 3 0 0 1 0-6zM4 12h2M18 12h2M12 4v2M12 18v2M6.300 6.300l1.500 1.500M16.200 16.200l1.500 1.500M17.700 6.300l-1.500 1.500M7.800 16.200l-1.500 1.500", person: "M12 4a4 4 0 1 1 0 8 4 4 0 0 1 0-8zM4.500 20c.8-4 4-5.500 7.500-5.500s6.700 1.500 7.500 5.500", server: "M4 5h16v6H4zM4 13h16v6H4zM7.500 8h.01M7.500 16h.01",
    search: "M10.500 4a6.500 6.500 0 1 1 0 13 6.500 6.500 0 0 1 0-13zM15.500 15.500L20 20",
    plus: "M12 5v14M5 12h14", edit: "M4 20l1-4L16 5l3 3L8 19zM14 7l3 3",
    unlist: "M12 4a8 8 0 1 1 0 16 8 8 0 0 1 0-16zM8.500 12h7",
    sound: "M4 10v4h3.500l5 4V6l-5 4zM16 9.500a4 4 0 0 1 0 5M18.500 7a7.500 7.500 0 0 1 0 10",
    fork: "M12 21v-7M12 14c0-4-6-3-6-9M12 14c0-4 6-3 6-9M3.500 7.500L6 5l2.500 2.500M15.500 7.500L18 5l2.500 2.500", jump: "M4 12h13M12 6.500l5.500 5.500-5.500 5.500M20.500 5v14", hangup: "M4 14.500c4.500-4.500 11.500-4.500 16 0l-2.200 2.700-3.300-1.500v-2.400a10 10 0 0 0-5 0v2.400l-3.300 1.500z", up: "M6 14l6-6 6 6", down: "M6 10l6 6 6-6", copy: "M9 9h11v11H9zM5 15H4V4h11v1", clock: "M12 4a8 8 0 1 1 0 16 8 8 0 0 1 0-16zM12 7.500V12l3 2", menu: "M5 5h3v3H5zM10.500 5h3v3h-3zM16 5h3v3h-3zM5 10.500h3v3H5zM10.500 10.500h3v3h-3zM16 10.500h3v3h-3zM10.500 16h3v3h-3z", repeat: "M5 11V9a3 3 0 0 1 3-3h10M15 3l3 3-3 3M19 13v2a3 3 0 0 1-3 3H6M9 21l-3-3 3-3", music: "M9 18V6l10-2v12M9 18a2.500 2.500 0 1 1-5 0 2.500 2.500 0 0 1 5 0zM19 16a2.500 2.500 0 1 1-5 0 2.500 2.500 0 0 1 5 0z",
    setup: "M4 7h9M17 7h3M4 17h3M11 17h9M15 4.500v5M9 14.500v5", upload: "M12 15.500V4.500M7.500 9L12 4.500 16.500 9M5 20h14", undo: "M8 5L4 9l4 4M4 9h10a5 5 0 0 1 0 10H8",
    trash: "M4 7h16M9 7V4h6v3M6.500 7l1 13h9l1-13M10 11v5M14 11v5",
    check: "M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6zM9 12l2 2 4-4",
    block: "M12 4a8 8 0 1 1 0 16 8 8 0 0 1 0-16zM6.500 6.500l11 11",
    play: "M8 5l11 7-11 7z", pause: "M7 5h3.500v14H7zM13.500 5H17v14h-3.500z",
    stop: "M6.500 6.500h11v11h-11z",
    back: "M11 7l-5 5 5 5M18 7l-5 5 5 5", forward: "M13 7l5 5-5 5M6 7l5 5-5 5",
    download: "M12 4v11M7.500 11l4.500 4.500 4.500-4.500M5 20h14", close: "M6 6l12 12M18 6L6 18",
  };
  const VIEWS = { "/": [tr`Übersicht`, "home"], "/live/": ["Live", "live"], "/calls/": [tr`Anrufe`, "calls"], "/lists/": [tr`Anruflisten`, "lists"], "/recordings/": [tr`Aufnahmen`, "mic"], "/sounds/": [tr`Ansagen`, "sound"], "/setup/": [tr`Einrichtung`, "setup"], "/admin/": [tr`Verwaltung`, "admin"] };
  // Recht, das eine Seite verlangt. Der Server prueft es selbst, hier geht es nur um die Anzeige
  const NEEDS = { "/live/": "calls", "/calls/": "calls", "/recordings/": "recordings", "/setup/": "config", "/sounds/": "config", "/admin/": "admin" };
  const ALL_RIGHTS = ["calls", "lists", "recordings", "delete", "admin", "config", "publish", "switch", "users"];

  let fresh = new Set(), state = null, seen = "", update = () => {}, follow = () => {}, leave = () => {}, firstLoad = null, tag = "", query = "", filter = "", line = "", shown = 50;

  // ---- Hilfen: Texte landen immer als Text im Dokument, nie als HTML ----
  function h(tag, props = {}, ...children) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v === undefined || v === null || v === false) continue;
      if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? "" : v);
    }
    el.append(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false));
    return el;
  }
  function icon(name) {
    const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg"), path = document.createElementNS(ns, "path");
    svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("class", "icon"); svg.setAttribute("aria-hidden", "true");
    path.setAttribute("d", ICONS[name]); svg.append(path); return svg;
  }
  const iconButton = (name, label, onclick, cls = "") => h("button", { type: "button", class: `icon-btn ${cls}`, title: label, "aria-label": label, onclick }, icon(name));
  const badge = (list) => h("span", { class: `badge ${list}` }, NAMES[list]);
  const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  const time = (d) => d.toLocaleTimeString(LOCALE, { hour: "2-digit", minute: "2-digit" });
  const daysAgo = (d) => Math.round((new Date().setHours(0, 0, 0, 0) - new Date(d).setHours(0, 0, 0, 0)) / 864e5);
  function day(d) {
    const diff = daysAgo(d);
    if (diff === 0) return tr`Heute`;
    if (diff === 1) return tr`Gestern`;
    return d.toLocaleDateString(LOCALE, { weekday: "long", day: "numeric", month: "long", year: d.getFullYear() === new Date().getFullYear() ? undefined : "numeric" });
  }
  // +49171... wird als 0171... angezeigt, so wie man die Nummer kennt
  const pretty = (n) => { const [code, trunk] = state?.country || ["49", "0"]; return !n ? tr`Unterdrückte Nummer` : n.startsWith(`+${code}`) ? trunk + n.slice(code.length + 1) : n; };
  function member(number) {
    if (!state) return null;
    for (const list of ["whitelist", "blacklist"]) {
      const hit = number && state.lists[list].find((e) => e.number === number);
      if (hit) return { ...hit, list };
    }
    return null;
  }
  const person = (number, fallback, href) => {
    const known = member(number);
    return h("div", { class: "who" }, h("strong", { class: "num" }, link(known ? known.name : number ? pretty(number) : fallback || pretty(""), href)), known ? h("span", { class: "num" }, pretty(number)) : null);
  };
  function link(text, href) { return href ? h("a", { href }, text) : text; }
  const callUrl = (call) => `/calls/${call.id}`;
  // Angerufener Anschluss: Name aus der .env, sonst die laufende Nummer, sobald es mehrere gibt
  const lineName = (n) => !n ? "" : state?.lines[n] || (Object.keys(state?.lines || {}).length || n > 1 ? tr`Anschluss ${n}` : "");
  const passed = (flows) => flows.length === 1 ? flows[0] : { name: flows.map((f) => f.name).join(" → "), ring: flows.some((f) => f.ring), voicemail: flows.some((f) => f.voicemail) };
  // Der Ablauf, den der Anrufer erlebt hat. Aeltere Anrufe haben keinen vermerkt, damals hing er an der Liste
  const flowOf = (call) => call.flow ? passed(call.flow.split("+").map((id) => state?.flows[id] || { name: id })) : { whitelist: { name: tr`Direkt durch`, ring: true }, blacklist: { name: "Hotline" } }[call.path] || { name: tr`Warteschleife`, ring: true };
  const onlyFritzbox = (status) => Object.keys(status.boxes).every((id) => id === "fritzbox");
  const isHotline = (call) => !flowOf(call).ring && !flowOf(call).voicemail;
  const matches = (...texts) => {
    const q = query.trim().toLowerCase(), digits = q.replace(/[\s/()-]/g, "");
    return !q || texts.some((t) => t && (t.toLowerCase().includes(q) || (digits && t.includes(digits))));
  };

  // ---- Server ----
  // Nur echte Bedienung haelt die Sitzung am Leben, das Aktualisieren im Hintergrund nicht
  let used = true;
  for (const e of ["pointerdown", "keydown"]) addEventListener(e, () => { used = true; }, { capture: true, passive: true });
  async function request(url, body) {
    const background = used || body ? {} : { "X-Background": "1" }; used = false;
    let response;
    try {
      response = await fetch(url, body ? { method: "POST", headers: { "Content-Type": "application/json", "X-Requested-With": "web-ui" }, body: JSON.stringify(body) } : { headers: background });
    } catch { throw new Error(tr`Keine Verbindung zum Server`); }
    if (response.status === 401) { location.assign("/login"); return new Promise(() => {}); }
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || tr`Das hat nicht geklappt. Bitte noch einmal versuchen.`);
    return data;
  }
  function accept(data) {
    offline.hidden = true; tag = data.tag || ""; delete data.tag;
    if (!data.calls) data = { ...state, status: data.status }; // sonst nichts Neues
    const now = JSON.stringify(data);
    if (now === seen) return;
    const before = state && new Set(state.calls.map((c) => c.id));
    fresh = new Set(before ? data.calls.filter((c) => !before.has(c.id)).map((c) => c.id) : []);
    for (const right of ALL_RIGHTS) document.body.classList.toggle(`no-${right}`, !data.me.rights.includes(right));
    logout.title = tr`Angemeldet als ${data.me.name}`;
    seen = now; state = data; notice(); update();
  }
  async function refresh() {
    try { accept(await request(state && tag ? `/api/state?have=${tag}` : "/api/state")); } catch (err) { offline.textContent = tr`${err.message}. Die Anzeige ist möglicherweise veraltet.`; offline.hidden = false; }
  }
  // ---- Schalter: gelten sofort, ohne Veroeffentlichen ----
  const FOREVER = 9999999999;
  function untilText(until) {
    if (until >= FOREVER) return tr`bis auf Widerruf`;
    const end = new Date(until * 1000);
    return daysAgo(end) === 0 ? tr`bis ${time(end)} Uhr` : tr`bis ${end.toLocaleDateString(LOCALE, { weekday: "short", day: "2-digit", month: "2-digit" })}, ${time(end)} Uhr`;
  }
  async function setSwitch(entry, until) {
    accept(await request("/api/switch", { id: entry.id, until }));
    toast(until ? tr`„${entry.name}“ ist an, ${untilText(until)}` : tr`„${entry.name}“ ist aus`);
  }
  function switchDialog(entry) {
    const pad = (n) => String(n).padStart(2, "0"), soon = new Date(Date.now() + 2 * 3600e3);
    const at = h("input", { type: "datetime-local", name: "at", "aria-label": tr`Zeitpunkt`, value: `${soon.getFullYear()}-${pad(soon.getMonth() + 1)}-${pad(soon.getDate())}T${pad(soon.getHours())}:00` });
    const box = h("label", { hidden: true }, tr`Zeitpunkt`, at);
    dialog(tr`„${entry.name}“ einschalten`, [
      h("label", {}, tr`Wie lange`, h("select", { name: "span", onchange: (e) => { box.hidden = e.target.value !== "at"; at.required = !box.hidden; } },
        [["1", tr`1 Stunde`], ["day", tr`Bis Mitternacht`], ["at", tr`Bis zu einem Zeitpunkt`], ["forever", tr`Bis auf Widerruf`]].map(([value, text]) => h("option", { value }, text)))), box,
      h("p", { class: "dim" }, tr`Gilt ab dem nächsten Anruf.`),
    ], (form) => setSwitch(entry, { 1: () => Math.ceil(Date.now() / 1000) + 3600, day: () => new Date().setHours(24, 0, 0, 0) / 1000, at: () => Math.floor(new Date(form.get("at")) / 1000), forever: () => FOREVER }[form.get("span")]()), { label: tr`Einschalten` });
  }
  // Ein vergessener Schalter soll auf jeder Seite auffallen
  function notice() {
    const on = (state?.switches || []).filter((s) => s.until);
    switched.hidden = !on.length || location.pathname === "/";
    switched.replaceChildren(tr`Eingeschaltet: `, h("a", { href: "/" }, on.map((s) => `${s.name} ${untilText(s.until)}`).join(", ")));
  }
  async function saveEntry(entry, message, undo) {
    accept(await request("/api/lists", { action: "save", ...entry }));
    toast(message, undo);
  }
  async function removeEntry(entry) {
    try {
      accept(await request("/api/lists", { action: "delete", number: entry.number }));
      toast(tr`${entry.name} von der ${NAMES[entry.list]} gelöscht`, () => saveEntry(entry, tr`${entry.name} ist wieder da`));
    } catch (err) { toast(err.message); }
  }
  async function putOn(number, list) {
    const known = member(number);
    if (!known) return entryDialog({ number, list, name: "" });
    try { await saveEntry({ ...known, list }, tr`${known.name} steht jetzt auf der ${NAMES[list]}`, () => saveEntry(known, tr`${known.name} steht wieder auf der ${NAMES[known.list]}`)); }
    catch (err) { toast(err.message); }
  }

  // ---- Meldungen und Dialoge ----
  let toastTimer;
  function toast(text, undo) {
    document.querySelector(".toast")?.remove();
    const box = h("div", { class: "toast", role: "status" }, h("span", {}, text),
      undo && h("button", { type: "button", onclick: () => { box.remove(); Promise.resolve(undo()).catch((err) => toast(err.message)); } }, tr`Rückgängig`));
    document.body.append(box);
    clearTimeout(toastTimer); toastTimer = setTimeout(() => box.remove(), undo ? 8000 : 4000);
  }
  function dialog(title, content, submit, { label = tr`Speichern`, danger = false } = {}) {
    const error = h("p", { class: "error", role: "alert", hidden: true });
    const go = h("button", { class: `primary ${danger ? "danger" : ""}` }, label);
    let beside = false;
    const box = h("dialog", { "aria-labelledby": "dialog-title", onclose: () => box.remove(),
      // Nur ein Klick, der daneben beginnt, schliesst: Wer im Feld Text markiert und daneben loslaesst, verloere sonst alles
      onpointerdown: (e) => { beside = e.target === box; }, onclick: (e) => { if (beside && e.target === box) box.close(); } },
      h("form", { onsubmit: async (e) => {
        e.preventDefault(); go.disabled = true; error.hidden = true;
        try { await submit(new FormData(e.target)); box.close(); } catch (err) { error.textContent = err.message; error.hidden = false; go.disabled = false; }
      } }, h("h2", { id: "dialog-title" }, title), content, error,
      h("div", { class: "buttons" }, h("button", { type: "button", class: "btn", onclick: () => box.close() }, tr`Abbrechen`), go)));
    document.body.append(box); box.showModal();
    return box;
  }
  function entryDialog(entry = { number: "", name: "", list: "whitelist" }) {
    const old = member(entry.number);
    const option = (value, hint) => h("label", {}, h("input", { type: "radio", name: "list", value, checked: entry.list === value }), NAMES[value], h("small", {}, hint));
    const box = dialog(old ? tr`Eintrag bearbeiten` : tr`Nummer eintragen`, [
      h("label", {}, tr`Rufnummer`, h("input", { name: "number", type: "tel", required: true, maxlength: 40, autocomplete: "off", placeholder: "0171 1234567", value: entry.number && pretty(entry.number) })),
      h("label", {}, "Name", h("input", { name: "name", required: true, maxlength: 60, autocomplete: "off", value: entry.name })),
      h("fieldset", {}, h("legend", {}, tr`Liste`), h("div", { class: "choice" }, option("whitelist", state?.ways.whitelist), option("blacklist", state?.ways.blacklist))),
    ], async (form) => {
      const value = Object.fromEntries(form);
      await saveEntry({ ...value, old: old ? old.number : "" }, tr`${value.name.trim()} steht jetzt auf der ${NAMES[value.list]}`);
    });
    box.querySelector(entry.number ? "[name=name]" : "[name=number]").focus();
  }

  // ---- Player: bleibt beim Seitenwechsel bestehen ----
  const audio = new Audio(); audio.preload = "metadata";
  let current = null, dragging = false;
  const label = h("div", { class: "who" });
  const toggle = iconButton("play", tr`Abspielen`, () => audio.paused ? audio.play().catch(playError) : audio.pause(), "play");
  const at = h("span", { class: "num" }, "0:00"), total = h("span", { class: "num" }, "0:00");
  const seek = h("input", { type: "range", min: 0, max: 1000, value: 0, "aria-label": "Position", oninput: () => { dragging = true; showTime(seek.value / 1000 * length()); }, onchange: () => { audio.currentTime = seek.value / 1000 * length(); dragging = false; } });
  const speed = h("button", { type: "button", class: "btn speed num", "aria-label": tr`Geschwindigkeit`, title: tr`Geschwindigkeit`, onclick: () => { const steps = [1, 1.5, 2]; audio.defaultPlaybackRate = audio.playbackRate = steps[(steps.indexOf(audio.playbackRate) + 1) % 3]; speed.textContent = `${audio.playbackRate.toLocaleString(LOCALE)}×`; } }, "1×");
  const jump = (s) => { audio.currentTime = Math.min(Math.max(audio.currentTime + s, 0), length()); };
  const save = h("a", { class: "icon-btn", title: tr`Herunterladen`, "aria-label": tr`Herunterladen` }, icon("download"));
  const player = h("section", { class: "player", "aria-label": tr`Wiedergabe`, hidden: true },
    h("div", { class: "controls" }, iconButton("back", tr`10 Sekunden zurück`, () => jump(-10)), toggle, iconButton("forward", tr`10 Sekunden vor`, () => jump(10))),
    label, h("div", { class: "seek" }, at, seek, total), h("div", { class: "extra" }, speed, save, iconButton("close", tr`Wiedergabe schließen`, stop)));
  const length = () => Number.isFinite(audio.duration) ? audio.duration : current ? current.seconds : 0;
  function showTime(t) { const l = length(); at.textContent = clock(t); total.textContent = clock(l); const p = l ? t / l : 0; if (!dragging) seek.value = Math.round(p * 1000); seek.style.setProperty("--done", `${p * 100}%`); seek.setAttribute("aria-valuetext", tr`${clock(t)} von ${clock(l)}`); }
  function playError(err) { if (err.name !== "AbortError") { toast(tr`Die Aufnahme lässt sich nicht abspielen.`); } }
  const fileUrl = (rec) => `/recordings/file/${encodeURIComponent(rec.file)}`;
  const saveName = (rec) => rec.file.replace(/\.\w+$/, "") + ".wav";
  function play(rec, from) {
    if (listenId) { hush(); update(); }
    if (from !== undefined && current?.file === rec.file) { audio.currentTime = from; return audio.play().catch(playError); }
    if (current && current.file === rec.file) return audio.paused ? audio.play().catch(playError) : audio.pause();
    current = rec; audio.src = fileUrl(rec); if (from) audio.addEventListener("loadedmetadata", () => { audio.currentTime = from; }, { once: true }); audio.play().catch(playError);
    const start = new Date(rec.start * 1000);
    label.replaceChildren(...person(rec.number, rec.file).childNodes); label.querySelector("span")?.remove();
    label.append(h("span", {}, `${day(start)}, ${time(start)}`));
    save.href = fileUrl(rec); save.setAttribute("download", saveName(rec));
    player.hidden = false; showTime(0); space(); update();
  }
  function stop() { audio.pause(); audio.removeAttribute("src"); audio.load(); current = null; player.hidden = true; space(); update(); }
  const space = () => document.documentElement.style.setProperty("--player", player.hidden ? "0px" : `${player.offsetHeight}px`);
  function playing() {
    const on = !audio.paused;
    document.querySelectorAll("[data-whole]").forEach((b) => { const me = on && current?.file === b.dataset.whole; b.replaceChildren(icon(me ? "stop" : "play"), me ? tr`Abspielen beenden` : tr`Aufnahme abspielen`); });
    toggle.replaceChildren(icon(on ? "pause" : "play")); toggle.title = on ? "Pause" : tr`Abspielen`; toggle.setAttribute("aria-label", toggle.title);
    document.querySelectorAll("[data-file]").forEach((b) => { const me = on && current && b.dataset.file === current.file; b.replaceChildren(icon(me ? "pause" : "play")); b.setAttribute("aria-label", me ? "Pause" : tr`Abspielen`); b.title = me ? "Pause" : tr`Abspielen`; });
  }
  for (const e of ["play", "pause", "ended"]) audio.addEventListener(e, playing);
  for (const e of ["timeupdate", "loadedmetadata", "seeked"]) audio.addEventListener(e, () => { if (!dragging) showTime(audio.currentTime); follow(); });
  audio.addEventListener("error", () => { if (current) toast(tr`Die Aufnahme lässt sich nicht abspielen.`); });
  document.addEventListener("keydown", (e) => {
    if (!current || e.ctrlKey || e.metaKey || e.altKey || document.querySelector("dialog[open]") || e.target.closest("input:not([type=range]),button,a,select")) return;
    if (e.key === " ") { e.preventDefault(); toggle.click(); }
    if (e.key === "ArrowLeft" && e.target !== seek) jump(-10);
    if (e.key === "ArrowRight" && e.target !== seek) jump(10);
  });
  // Grosser Knopf in den Details: startet und beendet
  function recordingButton(rec) {
    const button = h("button", { type: "button", class: "primary", onclick: () => current?.file === rec.file && !audio.paused ? stop() : play(rec) });
    button.dataset.whole = rec.file; return button;
  }
  const playButton = (rec) => { const b = iconButton("play", tr`Abspielen`, () => play(rec), "play"); b.dataset.file = rec.file; return b; };

  // ---- Zeilen ----
  function outcome(call) {
    const way = flowOf(call), message = recordingOf(call);
    if (message?.voicemail && message.seconds >= 2) return [tr`Nachricht hinterlassen`, message.seconds];
    if (isHotline(call)) return [way.name, call.seconds];
    // Aeltere Anrufe wissen nicht, ob die Voicemail dran war. Ohne Telefon im Ablauf gibt es nur sie
    if (call.voicemail || (way.voicemail && !way.ring && !call.result)) return [tr`Keine Nachricht hinterlassen`, call.seconds];
    const texts = { ANSWER: tr`Angenommen`, BUSY: tr`Besetzt oder abgelehnt`, NOANSWER: tr`Nicht angenommen`, CANCEL: tr`Hat beim Klingeln aufgelegt`, "": tr`Hat vor dem Klingeln aufgelegt` };
    return [texts[call.result] ?? tr`Telefon nicht erreichbar`, call.result === "ANSWER" ? call.talk : call.seconds];
  }
  // Die Aufnahme beginnt nach Begruessung und Hinweis, aber immer waehrend des Anrufs
  function recordingOf(call) {
    const during = state.recordings.filter((r) => r.number === call.number && (call.number || r.file.startsWith("-")) && r.start > call.start - 3 && r.start <= call.start + call.seconds + 2);
    return during.sort((a, b) => (b.voicemail || false) - (a.voicemail || false) || a.start - b.start)[0] || null; // die Voicemail zuerst
  }
  // Die Plakette zeigt die Liste zum Zeitpunkt des Anrufs. Hat sich seitdem etwas geaendert, steht es darunter.
  function memberCell(call, known) {
    const then = NAMES[call.path] && call.path !== "unbekannt" ? call.path : null, now = known ? known.list : null;
    return h("div", { class: "member" }, then ? badge(then) : h("span", { class: "dim" }, tr`Keine Liste`),
      call.number && then !== now ? h("small", { class: "dim" }, now ? tr`jetzt ${NAMES[now]}` : tr`jetzt keine Liste`) : null);
  }
  function callRow(call, withDay) {
    const start = new Date(call.start * 1000), known = member(call.number), rec = recordingOf(call), [text, seconds] = outcome(call);
    const listButton = (list, name) => known?.list === list ? null : iconButton(name, tr`Auf die ${NAMES[list]} setzen`, () => putOn(call.number, list));
    return h("li", { class: `row-call ${fresh.has(call.id) ? "fresh" : ""}` },
      h("div", { class: "when num dim" }, withDay ? `${daysAgo(start) < 2 ? day(start) : start.toLocaleDateString(LOCALE, { day: "2-digit", month: "2-digit" })}, ${time(start)}` : tr`${time(start)} Uhr`, lineName(call.line) ? h("small", { title: tr`Angerufene Nummer` }, tr`an ${lineName(call.line)}`) : null),
      person(call.number, "", callUrl(call)),
      h("div", { class: "result" }, text, " ", h("span", { class: "dim num", title: call.result === "ANSWER" ? tr`Gesprächsdauer` : tr`Dauer des Anrufs` }, clock(seconds))),
      memberCell(call, known),
      h("div", { class: "tools" }, rec && playButton(rec), call.number && h("span", { class: "tools", "data-right": "lists" }, listButton("whitelist", "check"), listButton("blacklist", "block"), known && [iconButton("edit", tr`Eintrag bearbeiten`, () => entryDialog(known)), iconButton("unlist", tr`Von der ${NAMES[known.list]} löschen`, () => removeEntry(known), "delete")])));
  }
  function grouped(items, start, row) {
    const out = []; let last = "", rows;
    for (const item of items) { const d = day(start(item)); if (d !== last) { last = d; rows = h("ul", { class: "rows" }); out.push(h("div", { class: "group" }, d), rows); } rows.append(row(item)); }
    return out;
  }
  // Bereiche mit eigenem Scrollbalken behalten beim Erneuern ihre Position
  const scrollAreas = () => Object.fromEntries([...view.querySelectorAll("[data-scroll]")].map((el) => [el.dataset.scroll, el.scrollTop]));
  const scrollBack = (tops) => view.querySelectorAll("[data-scroll]").forEach((el) => { if (tops?.[el.dataset.scroll]) el.scrollTop = tops[el.dataset.scroll]; });
  function redraw(draw) { const tops = scrollAreas(); draw(); scrollBack(tops); }
  const toTop = () => view.querySelectorAll("[data-scroll]").forEach((el) => { el.scrollTop = 0; });
  const empty = (text) => h("p", { class: "empty" }, text);
  const more = (count) => count > shown ? h("p", { class: "empty" }, h("button", { type: "button", class: "btn", onclick: () => { shown += 50; update(); } }, tr`Weitere anzeigen (${count - shown})`)) : null;
  const searchBox = (hint) => h("div", { class: "search" }, icon("search"), h("input", { type: "search", placeholder: hint, "aria-label": hint, value: query, oninput: (e) => { query = e.target.value; shown = 50; update(); toTop(); } }));
  const head = (title, ...actions) => h("div", { class: "head" }, h("h1", { tabindex: -1 }, title), h("div", { class: "actions" }, actions));
  const addButton = () => h("button", { type: "button", class: "primary", "data-right": "lists", onclick: () => entryDialog() }, icon("plus"), tr`Nummer eintragen`);

  // ---- Seiten: Kopf einmal bauen, danach nur den Inhalt erneuern ----
  const PAGES = {
    "/"(root) {
      const status = h("div", { class: "status" }), list = h("div"), switches = h("section", { class: "panel", hidden: true });
      const start = h("section", { class: "panel start", hidden: true, "data-right": "config" }, h("header", {}, h("h2", {}, tr`Erste Schritte`)), h("ol", {},
        h("li", {}, tr`Lege in der Fritzbox unter Telefonie, Telefoniegeräte ein IP-Telefon an, das nur auf die Nummer für Kerberos reagiert.`),
        h("li", {}, tr`Trage es unter `, h("a", { href: "/setup/" }, tr`Einrichtung`), tr` bei Anschlüsse ein, zusammen mit der Adresse der Fritzbox, und veröffentliche.`),
        h("li", {}, tr`Ruf die Nummer an. Dein Haustelefon klingelt, und der Anruf erscheint hier.`),
        h("li", {}, tr`Nimm unter `, h("a", { href: "/sounds/" }, tr`Ansagen`), tr` eigene Ansagen auf und baue daraus Abläufe.`)));
      root.append(head(tr`Übersicht`, addButton()), start, status, switches, h("section", { class: "panel" }, h("header", {}, h("h2", {}, tr`Letzte Anrufe`), h("a", { href: "/calls/" }, tr`Alle Anrufe`)), list));
      return () => {
        start.hidden = state.ready;
        const none = !state.switches.length; switches.hidden = none && (!state.ready || !state.me.rights.includes("config"));
        switches.replaceChildren(...(none ? [h("header", {}, h("h2", {}, tr`Schalter`), h("a", { class: "btn", href: "/setup/", onclick: () => { wantSwitch = true; } }, icon("plus"), tr`Schalter anlegen`)),
          h("div", { class: "note-box" }, h("p", {}, tr`Damit änderst du mit einem Klick, was Anrufer erleben, zum Beispiel im Urlaub. Ein Schalter erscheint hier, sobald er veröffentlicht ist.`))] : [h("header", {}, h("h2", {}, tr`Schalter`)), h("ul", { class: "rows items" }, state.switches.map((s) => h("li", {},
          h("div", { class: "who" }, h("strong", {}, s.name), h("span", { class: "line" }, h("span", { class: `lamp ${s.until ? "on" : "off"}` }), s.until ? tr`An, ${untilText(s.until)}` : tr`Aus`)),
          h("div", { class: "tools", "data-right": "switch" }, h("button", { type: "button", class: "btn", "aria-label": s.until ? tr`„${s.name}“ ausschalten` : tr`„${s.name}“ einschalten`, onclick: () => s.until ? setSwitch(s, 0).catch((err) => toast(err.message)) : switchDialog(s) }, s.until ? tr`Ausschalten` : tr`Einschalten`)))))]));
        const s = state.status, today = new Date().setHours(0, 0, 0, 0) / 1000;
        const ok = s.running && s.registered;
        const todays = state.calls.filter((c) => c.start >= today);
        status.replaceChildren(
          h("div", {}, h("dl", {}, h("dt", {}, tr`Telefonanlage`), h("dd", { class: "line" }, h("span", { class: `lamp ${ok ? "on" : ""}` }), ok ? (onlyFritzbox(s) ? tr`Mit der Fritzbox verbunden` : tr`Verbunden`) : s.running ? (onlyFritzbox(s) ? tr`Nicht bei der Fritzbox angemeldet` : tr`Nicht angemeldet`) : tr`Asterisk antwortet nicht`))),
          cell(tr`Aktive Anrufe`, s.active ? h("a", { href: "/live/" }, s.active) : 0), cell(tr`Anrufe heute`, todays.length),
          cell(tr`Hotline, 30 Tage`, state.month.filter(isHotline).reduce((sum, c) => sum + c.count, 0)));
        list.replaceChildren(state.calls.length ? h("ul", { class: "rows" }, state.calls.slice(0, 8).map((c) => callRow(c, true))) : empty(tr`Noch keine Anrufe aufgezeichnet. Der Verlauf beginnt mit dem nächsten Anruf.`));
      };
    },
    "/calls/"(root) {
      root.classList.add("fill");
      const list = h("section", { class: "panel", "data-scroll": "list", tabindex: 0, "aria-label": tr`Anrufverlauf` }), segments = h("div", { class: "segments", role: "group", "aria-label": tr`Nach Weg filtern` });
      const lineBox = h("select", { class: "lines", "aria-label": tr`Nach angerufener Nummer filtern`, hidden: true, onchange: (e) => { line = e.target.value; shown = 50; update(); toTop(); } });
      root.append(head(tr`Anrufe`), h("div", { class: "filters" }, searchBox(tr`Name oder Nummer suchen`), lineBox, segments), list);
      return () => {
        segments.replaceChildren(...[["", tr`Alle`], ...Object.entries(NAMES)].map(([value, text]) => h("button", { type: "button", "aria-pressed": String(filter === value), onclick: () => { filter = value; shown = 50; update(); toTop(); segments.querySelector("[aria-pressed=true]").focus(); } }, text)));
        const used = [...new Set(state.calls.map((c) => c.line).filter(Boolean))].sort();
        lineBox.hidden = used.length < 2; if (used.length < 2) line = "";
        lineBox.replaceChildren(h("option", { value: "" }, tr`Alle Nummern`), ...used.map((n) => h("option", { value: n, selected: String(n) === line }, lineName(n))));
        const found = state.calls.filter((c) => (!filter || c.path === filter) && (!line || String(c.line) === line) && matches(member(c.number)?.name, c.number, pretty(c.number), lineName(c.line), flowOf(c).name));
        list.replaceChildren(...(found.length ? grouped(found.slice(0, shown), (c) => new Date(c.start * 1000), (c) => callRow(c)) : [empty(state.calls.length ? tr`Kein Anruf passt dazu.` : tr`Noch keine Anrufe aufgezeichnet. Der Verlauf beginnt mit dem nächsten Anruf.`)]), more(found.length) || "");
      };
    },
    "/lists/"(root) {
      root.classList.add("fill");
      const lists = h("div", { class: "two" });
      root.append(head(tr`Anruflisten`, h("a", { class: "btn", "data-right": "lists", href: "/lists/listen.conf", download: "listen.conf" }, icon("download"), tr`Sicherung`), addButton()), h("div", { class: "filters" }, searchBox(tr`Name oder Nummer suchen`)), lists);
      return () => lists.replaceChildren(...[["whitelist", state.ways.whitelist, "blacklist", "block"], ["blacklist", state.ways.blacklist, "whitelist", "check"]].map(([list, hint, other, sign]) => {
        const all = state.lists[list], found = all.filter((e) => matches(e.name, e.number, pretty(e.number))).sort((a, b) => a.name.localeCompare(b.name, "de"));
        return h("section", { class: "panel" }, h("header", {}, h("h2", {}, NAMES[list], h("small", { class: "dim" }, hint)), h("span", { class: "dim num" }, all.length)),
          h("div", { class: "area", "data-scroll": list, tabindex: 0, role: "region", "aria-label": NAMES[list] }, found.length ? h("ul", { class: "rows" }, found.map((e) => h("li", { class: "row-entry" }, person(e.number), h("div", { class: "tools", "data-right": "lists" },
            iconButton(sign, tr`Auf die ${NAMES[other]} verschieben`, () => putOn(e.number, other)), iconButton("edit", tr`Bearbeiten`, () => entryDialog({ ...e, list })), iconButton("trash", tr`Löschen`, () => removeEntry({ ...e, list }), "delete"))))) : empty(all.length ? tr`Kein Eintrag passt dazu.` : tr`Noch keine Nummer eingetragen.`)));
      }));
    },
    "/recordings/"(root) {
      root.classList.add("fill");
      const list = h("section", { class: "panel", "data-scroll": "list", tabindex: 0, "aria-label": tr`Aufnahmen` });
      const kept = h("p", { class: "dim" });
      root.append(head(tr`Aufnahmen`), h("div", { class: "filters" }, searchBox(tr`Name oder Nummer suchen`), kept), list);
      return () => {
        kept.textContent = state.keep ? tr`Nach ${state.keep} Tagen automatisch gelöscht` : "";
        const callOf = new Map(); for (const c of state.calls) { const r = recordingOf(c); if (r && !callOf.has(r)) callOf.set(r, c); }
        const found = state.recordings.filter((r) => matches(member(r.number)?.name, r.number, pretty(r.number), r.file));
        list.replaceChildren(...(found.length ? grouped(found.slice(0, shown), (r) => new Date(r.start * 1000), (r) => h("li", { class: `row-rec ${current?.file === r.file ? "current" : ""}` }, playButton(r), person(r.number, r.file.startsWith("-") ? "" : r.file, callOf.has(r) && callUrl(callOf.get(r))),
          h("div", { class: "when num dim" }, tr`${time(new Date(r.start * 1000))} Uhr`, r.voicemail && h("small", {}, "Voicemail")), h("div", { class: "len num dim" }, clock(r.seconds)),
          h("div", { class: "tools" }, h("a", { class: "icon-btn", href: fileUrl(r), download: saveName(r), title: tr`Herunterladen`, "aria-label": tr`Herunterladen` }, icon("download")), h("span", { "data-right": "delete" }, iconButton("trash", tr`Löschen`, () => removeRecording(r), "delete")))))
          : [empty(state.recordings.length ? tr`Keine Aufnahme passt dazu.` : tr`Noch keine Aufnahmen. Aufgezeichnet wird nur, wo es ein Ablauf vorsieht, und auf der Voicemail.`)]), more(found.length) || "");
        playing();
      };
    },
  };
  // ---- Anrufdetails ----
  const SVG = "http://www.w3.org/2000/svg";
  function s(tag, props = {}, ...children) { const el = document.createElementNS(SVG, tag); for (const [k, v] of Object.entries(props)) if (v !== undefined) el.setAttribute(k, v); el.append(...children); return el; }
  const LANE = 76, TOP = 34, HALF = 25, KINDS = { ansage: tr`Ansage`, musik: tr`Musik`, spot: "Spot" };
  const clockAt = (zero, t) => new Date((zero + t) * 1000).toLocaleTimeString(LOCALE);
  const unit = (v, u) => v === null || v === undefined ? tr`Nicht gemessen` : `${v.toLocaleString(LOCALE)} ${u}`;
  const cell = (title, value, hint) => h("div", {}, h("dl", {}, h("dt", {}, title), h("dd", { class: "num" }, value), hint && h("small", {}, hint)));
  const facts = (rows) => h("dl", { class: "facts" }, rows.filter((r) => r && r[1] !== "" && r[1] !== null).map(([k, v]) => [h("dt", {}, k), h("dd", {}, v)]));
  function wave(levels, x, step, mid, cls) {
    if (!levels.length) return s("g");
    levels = levels.map((v) => Math.pow(v / 100, 1.7) * 100); // laute Stellen deutlicher absetzen
    const up = levels.map((v, i) => `${(x + i * step).toFixed(1)},${(mid - 1 - v / 100 * HALF).toFixed(1)}`), last = (x + levels.length * step).toFixed(1);
    const down = levels.map((v, i) => `${(x + i * step).toFixed(1)},${(mid + 1 + v / 100 * HALF).toFixed(1)}`).reverse();
    return s("path", { class: cls, d: `M${up.join("L")}L${last},${mid - 1}L${last},${mid + 1}L${down.join("L")}Z` });
  }
  function speaking(flow) {
    const out = [], levels = flow.record?.voice || [];
    levels.forEach((v, i) => { if (v < 25) return; const t = flow.record.start + i * flow.step, last = out[out.length - 1]; if (last && t - last[1] < 0.8) last[1] = t + flow.step; else out.push([t, t + flow.step]); });
    return out.filter(([a, b]) => b - a >= 0.25);
  }
  // Laufender Anruf: alle zwei Sekunden neu, Vergroesserung und Auswahl bleiben
  let listenId = null, listenStop = null;
  function hush() { listenStop?.(); listenStop = null; listenId = null; }
  async function listen(id) {
    const context = new AudioContext({ latencyHint: "interactive" }), abort = new AbortController();
    listenId = id; listenStop = () => { abort.abort(); context.close(); };
    try {
      const response = await fetch(`/api/live/audio/${id}`, { signal: abort.signal });
      if (!response.ok) throw new Error(tr`kein Ton`);
      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
      let next = 0, rate = 16000, text = "";
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        text += value;
        const parts = text.split("\n\n"); text = parts.pop();
        for (const part of parts) {
          const data = part.slice(part.indexOf("data: ") + 6);
          if (part.startsWith("event: rate")) { rate = Number(data); continue; }
          const bytes = Uint8Array.from(atob(data), (c) => c.charCodeAt(0)), view = new DataView(bytes.buffer);
          // Vorrat gegen Aussetzer. Staut sich Ton an, wird der alte uebersprungen, sonst bliebe die Verzoegerung fuer immer
          const now = context.currentTime; if (next < now) next = now + 0.25;
          const skip = next - now > 0.8 ? Math.min(Math.round((next - now - 0.3) * rate), bytes.length >> 1) : 0, count = (bytes.length >> 1) - skip;
          if (count <= 0) continue;
          const buffer = context.createBuffer(1, count, rate), out = buffer.getChannelData(0);
          for (let i = 0; i < count; i++) out[i] = view.getInt16((i + skip) * 2, true) / 32768;
          const source = context.createBufferSource(); source.buffer = buffer; source.connect(context.destination);
          source.start(next); next += buffer.duration;
        }
      }
    } catch (err) { if (err.name !== "AbortError") toast(tr`Mithören ist gerade nicht möglich.`); }
    if (listenId === id && !abort.signal.aborted) { hush(); update(); }
  }
  function livePage(root) {
    let gone = false, chosen = "", known = [], finished = false, busy = false; const memory = { zoom: 1 };
    const tabs = h("div", { class: "filters" }), body = h("div");
    const render = (data) => {
      known = data.calls;
      const detail = data.detail;
      if (chosen && detail && !detail.call.live && !finished) { finished = true; refresh(); } // die neue Aufnahme nachladen
      if (!detail) { chosen = ""; body.classList.remove("fit"); tabs.replaceChildren(); body.replaceChildren(head("Live"), h("section", { class: "panel" }, empty(tr`Gerade wird nicht telefoniert. Sobald ein Anruf kommt, erscheint er hier von selbst.`))); return; }
      chosen = detail.call.id;
      tabs.replaceChildren(...(known.length > 1 || (finished && known.length) ? [h("div", { class: "segments", role: "group", "aria-label": tr`Laufende Anrufe` }, known.map((c) => h("button", { type: "button", "aria-pressed": String(c.id === chosen), onclick: () => { hush(); chosen = c.id; finished = false; memory.zoom = 1; load(); } }, member(c.number)?.name || pretty(c.number))))] : []));
      const scroll = scrollY; buildCall(body, detail, memory, finished ? "ended" : "live"); scrollTo(0, scroll);
    };
    const load = async () => {
      if (busy || !state) return; busy = true;
      try { const data = await request(`/api/live${chosen ? `?id=${encodeURIComponent(chosen)}` : ""}`); if (!gone) { offline.hidden = true; render(data); } }
      catch (err) { if (!gone) { offline.textContent = err.message; offline.hidden = false; } }
      busy = false;
    };
    root.append(tabs, body); body.append(head("Live"), empty(tr`Wird geladen …`));
    const timer = setInterval(() => { if (!document.hidden && !finished) load(); else if (finished && !document.hidden) request("/api/live").then((d) => { if (!gone && JSON.stringify(d.calls) !== JSON.stringify(known)) { known = d.calls; if (known.length) { chosen = known[0].id; finished = false; memory.zoom = 1; load(); } } }).catch(() => {}); }, 2000);
    leave = () => { gone = true; clearInterval(timer); memory.stop?.(); hush(); document.querySelector(".tip")?.remove(); };
    load(); update = () => { if (state && !chosen) load(); };
  }
  const crumbs = (text) => h("nav", { class: "crumbs", "aria-label": tr`Pfad` }, h("a", { href: "/calls/" }, tr`Anrufe`), h("span", { "aria-hidden": "true" }, "›"), h("span", {}, text));
  function callPage(root, id) {
    root.append(h("p", { class: "empty" }, tr`Anruf wird geladen …`));
    let gone = false; const memory = { zoom: 1 }; leave = () => { gone = true; memory.stop?.(); document.querySelector(".tip")?.remove(); };
    Promise.all([request(`/api/calls/${encodeURIComponent(id)}`), firstLoad]).then(([data]) => { if (!gone) { buildCall(root, data, memory); enter(); } }).catch((err) => { if (!gone) root.replaceChildren(crumbs(tr`Anruf`), h("h1", { tabindex: -1 }, tr`Anruf`), empty(err.message)); });
  }
  function buildCall(root, { call, flow }, memory, mode = "") {
      root.classList.add("fit");
      memory.stop?.(); let observer; const live = mode === "live", left = memory.left, pinned = memory.pinned;
      const start = new Date(call.start * 1000), known = () => member(call.number), who = () => known()?.name || pretty(call.number), [text] = outcome(call);
      const actions = h("div", { class: "actions" }), title = h("h1", { tabindex: -1 }), trail = h("div");
      root.replaceChildren(trail, h("div", { class: "head" }, title, actions));
      const rec = flow?.record?.exists ? state?.recordings?.find((r) => r.file === flow.record.file) || { file: flow.record.file, number: call.number, start: call.start, seconds: 0 } : null;
      update = () => {
        if (!state) return;
        const k = known(); title.textContent = who(); trail.replaceChildren(mode ? h("p", { class: "crumbs" }, h("span", { class: `lamp ${live ? "live" : "off"}` }), live ? tr`Laufender Anruf` : tr`Anruf beendet`) : crumbs(`${who()}, ${day(start)} ${time(start)}`)); document.title = `${live ? "Live: " : ""}${who()} · ${BRAND}`;
        const put = (list) => k?.list !== list && call.number && h("button", { type: "button", class: "btn", onclick: () => putOn(call.number, list) }, icon(list === "whitelist" ? "check" : "block"), tr`Auf ${NAMES[list]}`);
        actions.replaceChildren(...[k && h("span", { class: `badge ${k.list}` }, tr`Aktuell auf ${NAMES[k.list]}`), put("whitelist"), put("blacklist"), k && h("button", { type: "button", class: "btn", title: tr`Von der ${NAMES[k.list]} löschen`, onclick: () => removeEntry(k) }, icon("unlist"), tr`Von Liste löschen`), rec && recordingButton(rec),
          live && flow?.record && h("button", { type: "button", class: "primary", "aria-pressed": String(listenId === call.id), onclick: (e) => { if (listenId === call.id) { hush(); update(); return; } stop(); listen(call.id); update(); } }, icon(listenId === call.id ? "stop" : "play"), listenId === call.id ? tr`Mithören beenden` : tr`Mithören`)].filter(Boolean)); playing();
      };
      update();
      const loss = (q) => q && (q.lossIn === null && q.lossOut === null ? null : Math.max(q.lossIn ?? 0, q.lossOut ?? 0)), q = call.quality[0];
      const enders = { anrufer: tr`Anrufer`, telefon: tr`Haustelefon`, anlage: tr`Telefonanlage` };
      const phase = () => { const seg = flow.heard[flow.heard.length - 1], open = (l) => l.some(([a, b]) => b >= flow.end - 0.01); return open(flow.talks) ? tr`Im Gespräch` : open(flow.rings) ? tr`Es klingelt` : seg && seg.end >= flow.end - 0.3 ? KINDS[seg.kind] : flow.record?.voicemail ? tr`Spricht auf die Voicemail` : isHotline(call) ? tr`Wartet auf Eingabe` : tr`Wird verbunden`; };
      const spots = flow ? flow.heard.filter((x) => x.kind === "spot").length : 0;
      root.append(h("div", { class: "status five" }, cell(tr`Dauer`, clock(flow ? flow.end : call.seconds), tr`${time(start)} Uhr`),
        (call.voicemail || flow?.record?.voicemail || (flowOf(call).voicemail && !flowOf(call).ring)) && !flow?.rings.length ? cell(tr`Nachricht`, flow?.record ? clock(Math.max(0, flow.end - flow.record.start)) : "–", flow?.record ? live ? tr`wird aufgenommen` : tr`ab dem Signalton` : tr`keine hinterlassen`) :
        isHotline(call) ? cell(tr`Gehörte Spots`, spots, tr`während des Anrufs`) : cell(tr`Bis zum Abheben`, flow?.talks.length ? clock(flow.talks[0][0]) : "–", flow?.talks.length ? tr`Gespräch ${clock(flow.talks[0][1] - flow.talks[0][0])}` : live ? tr`Noch nicht abgehoben` : text),
        cell(tr`Paketverlust`, loss(q) === null || !q ? "–" : `${loss(q).toLocaleString(LOCALE)} %`, q ? tr`Leitung zum Anrufer` : live ? tr`Nach dem Anruf` : tr`Nicht gemessen`), cell("Jitter", q ? `${q.jitter.toLocaleString(LOCALE)} ms` : "–", q ? tr`Leitung zum Anrufer` : live ? tr`Nach dem Anruf` : tr`Nicht gemessen`),
        live ? cell(tr`Zustand`, phase()) : cell(tr`Aufgelegt von`, enders[flow?.hangup] || "–", flow ? clockAt(flow.zero, flow.end) : "")));
      const phoneQ = call.quality[1];
      const info = h("section", { class: "panel" }, h("header", {}, h("h2", {}, tr`Anrufdetails`)), facts([
        [tr`Rufnummer`, pretty(call.number)], [tr`Datum`, start.toLocaleDateString(LOCALE, { weekday: "long", day: "numeric", month: "long", year: "numeric" })], [tr`Uhrzeit`, live ? tr`Seit ${start.toLocaleTimeString(LOCALE)}` : tr`${start.toLocaleTimeString(LOCALE)} bis ${clockAt(call.start, call.seconds)}`],
        [tr`Angerufen`, lineName(call.line)], [tr`Liste`, NAMES[call.path]], [tr`Ablauf`, flowOf(call).name], [tr`Ergebnis`, live ? "" : text], [tr`Codec Anrufer`, call.codecs[0].toUpperCase() || tr`Unbekannt`], [tr`Codec Haustelefon`, call.codecs[1].toUpperCase() || tr`Nicht verbunden`],
        [tr`Verlust Haustelefon`, phoneQ && loss(phoneQ) !== null ? `${loss(phoneQ).toLocaleString(LOCALE)} %` : ""], [tr`Jitter Haustelefon`, phoneQ ? unit(phoneQ.jitter, "ms") : ""],
        [tr`Aufzeichnung`, flow?.record ? live ? tr`Läuft` : flow.record.exists ? tr`Vorhanden` : tr`Gelöscht` : tr`Nicht aufgezeichnet`], [tr`Davor`, flow?.record?.before ? tr`Ebenfalls aufgezeichnet, siehe Aufnahmen` : ""], [tr`Kennung`, call.id]]));
      if (!flow) { root.append(h("div", { class: "detail" }, h("section", { class: "panel" }, empty(tr`Zu diesem Anruf gibt es keinen aufgezeichneten Ablauf mehr.`)), info)); return; }

      const voice = speaking(flow), items = [];
      items.push([0, "", tr`Anruf`, tr`Anruf kommt an`]);
      flow.keys.forEach((k) => items.push([k.at, "voice", tr`Anrufer`, k.key === "?" ? tr`Drückt eine ungültige Taste` : tr`Drückt die ${k.key}`]));
      flow.heard.forEach((x) => items.push([x.start, x.kind, KINDS[x.kind], x.label, x.cut ? tr`${x.text} (abgebrochen)`.trim() : x.text, x.end]));
      voice.forEach(([a, b]) => items.push([a, "voice", tr`Anrufer`, tr`Ist zu hören, ${(b - a).toLocaleString(LOCALE, { maximumFractionDigits: 1 })} Sekunden`, "", b]));
      flow.rings.forEach(([a]) => items.push([a, "phone", tr`Haustelefon`, tr`Beginnt zu klingeln`]));
      flow.talks.forEach(([a, b]) => { items.push([a, "phone", tr`Haustelefon`, tr`Hebt ab, Gespräch beginnt`]); });
      if (flow.record) items.push([flow.record.start, "", tr`Anlage`, flow.record.voicemail ? tr`Voicemail nimmt auf` : tr`Aufzeichnung beginnt`]);
      if (!live) items.push([flow.end, "", tr`Ende`, flow.hangup === "anrufer" ? tr`Anrufer legt auf` : flow.hangup === "telefon" ? tr`Am Haustelefon wird aufgelegt` : tr`Telefonanlage beendet den Anruf`]);
      items.sort((a, b) => a[0] - b[0]);

      // Zeitachse
      let zoom = memory.zoom, scale = 1, cross, headLine;
      const scroller = h("div", { class: "scroller", tabindex: 0, role: "img", "aria-label": tr`Zeitachse des Anrufs. Der Ablauf steht darunter als Liste.` }), H = TOP + 3 * LANE + 24;
      const mid = (lane) => TOP + lane * LANE + LANE / 2 + 5;
      const recTime = (t) => rec && t >= flow.record.start ? t - flow.record.start : null;
      function draw() {
        minus.disabled = all.disabled = zoom <= 1; plus.disabled = zoom >= 16; scroller.classList.toggle("whole", zoom <= 1);
        const width = Math.max(200, Math.floor(scroller.clientWidth * zoom)), pad = 34; scale = (width - 2 * pad) / flow.end;
        const x = (t) => pad + t * scale, svg = s("svg", { class: "chart", width, height: H, viewBox: `0 0 ${width} ${H}` });
        const step = [1, 2, 5, 10, 15, 30, 60, 120, 300].find((v) => v * scale >= 82) || 600;
        for (let t = 0; t <= flow.end; t += step) { svg.append(s("line", { class: "grid", x1: x(t), x2: x(t), y1: TOP, y2: H - 22 })); for (const y of [TOP - 6, H - 6]) if (y > TOP || (t > 0 && (flow.end - t) * scale > 76 && t * scale > 76)) { const label = s("text", { x: x(t), y, "text-anchor": "middle" }); label.textContent = clockAt(flow.zero, t); svg.append(label); } }
        for (let l = 0; l <= 3; l++) svg.append(s("line", { class: "grid", x1: pad, x2: width - pad, y1: TOP + l * LANE, y2: TOP + l * LANE }));
        const line = (cls, a, b, lane) => b > a && svg.append(s("line", { class: cls, x1: x(a), x2: x(b), y1: mid(lane), y2: mid(lane) }));
        for (let l = 0; l < 3; l++) line("dots", 0, flow.end, l);
        if (flow.record?.voice) svg.append(wave(flow.record.voice.slice(0, Math.ceil((flow.end - flow.record.start) / flow.step)), x(flow.record.start), flow.step * scale, mid(0), "voice"));
        flow.heard.forEach((seg) => { svg.append(wave(seg.levels, x(seg.start), Math.min(flow.step, (seg.end - seg.start) / seg.levels.length) * scale, mid(1), seg.kind));
          const room = Math.floor(((seg.end - seg.start) * scale - 6) / 6.4); if (room >= 5) { const label = s("text", { x: x(seg.start) + 3, y: TOP + LANE + 13 }); label.textContent = seg.label.length > room ? `${seg.label.slice(0, room - 1)}…` : seg.label; svg.append(label); } });
        flow.rings.forEach(([a, b]) => line("ring", a, b, 2)); flow.talks.forEach(([a, b]) => { line("solid", a, b, 2); if (!flow.record) line("solid", a, b, 0); });
        flow.keys.forEach((k) => { const label = s("text", { class: "tag-text", x: x(k.at), y: TOP + 17, "text-anchor": "middle" }); label.textContent = k.key; svg.append(s("rect", { class: "tag", x: x(k.at) - 8, y: TOP + 4, width: 16, height: 17, rx: 3 }), label); });
        for (const t of [0, flow.end]) { const label = s("text", { class: "edge-text", x: x(t), y: 15, "text-anchor": "middle" }); label.textContent = clockAt(flow.zero, t); svg.append(s("line", { class: "edge", x1: x(t), x2: x(t), y1: 20, y2: H - 22 }), s("rect", { class: "edge-tag", x: x(t) - 31, y: 1, width: 62, height: 20, rx: 3 }), label); }
        const lane = { anrufer: 0, anlage: 1, telefon: 2 }[flow.hangup] ?? 1, ex = x(flow.end), ey = mid(lane);
        if (!live) svg.append(s("circle", { class: "tag", cx: ex, cy: ey, r: 8 }), s("path", { d: `M${ex - 3} ${ey - 3}l6 6M${ex + 3} ${ey - 3}l-6 6`, stroke: "#111", "stroke-width": 1.8 }));
        cross = s("line", { class: "cross", y1: 20, y2: H - 22, visibility: "hidden" }); headLine = s("line", { class: "head-line", y1: 20, y2: H - 22, visibility: "hidden" }); svg.append(headLine, cross);
        const at = (e) => Math.min(Math.max((e.clientX - svg.getBoundingClientRect().left - pad) / scale, 0), flow.end);
        svg.addEventListener("pointermove", (e) => hover(at(e), e)); svg.addEventListener("pointerdown", (e) => hover(at(e), e)); svg.addEventListener("pointerleave", unhover);
        svg.addEventListener("click", (e) => { const t = recTime(at(e)); if (t !== null) play(rec, t); });
        scroller.replaceChildren(svg); follow();
      }
      function unhover() { cross?.setAttribute("visibility", "hidden"); document.querySelector(".tip")?.remove(); }
      function hover(t, e) {
        const px = 34 + t * scale; cross.setAttribute("x1", px); cross.setAttribute("x2", px); cross.setAttribute("visibility", "visible");
        const seg = flow.heard.find((x) => t >= x.start && t < x.end), within = (list) => list.some(([a, b]) => t >= a && t < b), level = flow.record?.voice?.[Math.floor((t - flow.record.start) / flow.step)];
        const loud = level === undefined || t < flow.record.start ? tr`Nicht aufgezeichnet` : level < 25 ? tr`Still` : level < 50 ? tr`Leise` : level < 75 ? "Normal" : tr`Laut`;
        document.querySelector(".tip")?.remove();
        const tip = h("div", { class: "tip" }, h("strong", { class: "num" }, `${clockAt(flow.zero, t)} (${clock(t)})`), h("dl", {}, h("dt", {}, tr`Anrufer hört`), h("dd", {}, seg ? `${KINDS[seg.kind]}: ${seg.label}` : within(flow.talks) ? tr`Dich` : tr`Nichts`), h("dt", {}, tr`Anrufer spricht`), h("dd", {}, loud), h("dt", {}, tr`Haustelefon`), h("dd", {}, within(flow.rings) ? tr`Klingelt` : within(flow.talks) ? tr`Im Gespräch` : tr`Nicht beteiligt`), recTime(t) !== null && [h("dt", {}, tr`Klick`), h("dd", {}, tr`Ab hier abspielen`)]));
        document.body.append(tip); const box = tip.getBoundingClientRect();
        tip.style.left = `${Math.max(8, e.clientX + 16 + box.width > innerWidth ? e.clientX - box.width - 16 : e.clientX + 16)}px`; tip.style.top = `${Math.max(8, Math.min(e.clientY + 16, innerHeight - box.height - 8))}px`;
      }
      const setZoom = (z) => { const center = (scroller.scrollLeft + scroller.clientWidth / 2) / scroller.scrollWidth; zoom = memory.zoom = Math.min(Math.max(z, 1), 16); draw(); scroller.scrollLeft = center * scroller.scrollWidth - scroller.clientWidth / 2; };
      const minus = h("button", { type: "button", class: "btn", "aria-label": tr`Verkleinern`, title: tr`Verkleinern`, onclick: () => setZoom(zoom / 2) }, "−"), all = h("button", { type: "button", class: "btn", title: tr`Ganzen Anruf zeigen`, onclick: () => setZoom(1) }, tr`Alles`), plus = h("button", { type: "button", class: "btn", "aria-label": tr`Vergrößern`, title: tr`Vergrößern`, onclick: () => setZoom(zoom * 2) }, "+");
      const zoomer = h("div", { class: "zoom" }, minus, all, plus);
      const laneName = (sign, name) => h("div", {}, icon(sign), h("span", {}, name));
      const timeline = h("section", { class: "panel" }, h("header", {}, h("h2", {}, tr`Teilnehmer`), zoomer), h("div", { class: "timeline" }, h("div", { class: "lanes" }, h("div"), laneName("person", who()), laneName("server", tr`Telefonanlage`), laneName("calls", tr`Haustelefon`), h("div")), scroller),
        !flow.record && h("p", { class: "empty" }, live ? tr`Keine Aufzeichnung: Die Stimmen der Teilnehmer sind nicht als Kurve zu sehen.` : tr`Dieser Anruf wurde nicht aufgezeichnet. Die Stimmen der Teilnehmer sind deshalb nicht als Kurve zu sehen.`));
      const list = h("ol", { class: "flow" }, items.map(([t, kind, group, name, more]) => { const jumpTo = recTime(t), body = [h("span", { class: "num dim" }, clockAt(flow.zero, t)), h("span", { class: `kind ${kind}` }, group), h("div", { class: "what" }, name, more ? h("p", {}, more) : null)];
        return h("li", {}, jumpTo === null ? h("div", { class: "step" }, body) : h("button", { type: "button", title: tr`Ab hier abspielen`, onclick: () => play(rec, jumpTo) }, body)); }));
      const flowBox = h("div", { class: "flow-box", tabindex: 0, role: "region", "aria-label": tr`Ablauf des Anrufs` }, list);
      // Wer selbst blaettert, wird ein paar Sekunden lang nicht von der Wiedergabe weggezogen
      let browsed = 0, shownRow = -1;
      for (const e of ["wheel", "touchmove", "pointerdown", "keydown"]) flowBox.addEventListener(e, () => { browsed = Date.now(); }, { passive: true });
      flowBox.addEventListener("scroll", () => { memory.flowTop = flowBox.scrollTop; memory.flowEnd = flowBox.scrollTop + flowBox.clientHeight >= flowBox.scrollHeight - 30; });
      const mark = (cls) => s("svg", { viewBox: "0 0 30 18" }, wave([25, 40, 48, 36, 46, 30, 42, 34, 25], 1, 3.1, 9, cls)), stroke = (cls) => { const g = s("svg", { viewBox: "0 0 30 18", class: "chart" }, s("line", { class: cls, x1: 0, x2: 30, y1: 9, y2: 9 })); return g; };
      const legend = h("section", { class: "panel" }, h("header", {}, h("h2", {}, tr`Diagrammlegende`)), h("ul", { class: "legend" }, [["voice", tr`Stimme des Anrufers`], ["ansage", tr`Ansage`], ["musik", tr`Musik`], ["spot", "Spot"]].map(([c, n]) => h("li", {}, mark(c), n)), [["ring", tr`Haustelefon klingelt`], ["solid", tr`Gespräch`], ["dots", tr`Kein Ton oder nicht aufgezeichnet`]].map(([c, n]) => h("li", {}, stroke(c), n))));
      root.append(h("div", { class: "detail" }, h("div", { class: "stack" }, timeline, h("section", { class: "panel flow-panel" }, h("header", {}, h("h2", {}, tr`Ablauf`), rec && h("span", { class: "dim" }, tr`Anklicken spielt ab dieser Stelle`)), flowBox)), h("div", { class: "stack" }, info, legend)));
      follow = () => {
        const on = rec && current?.file === rec.file, t = on ? audio.currentTime + flow.record.start : -1;
        if (headLine) { const px = 34 + t * scale; headLine.setAttribute("x1", px); headLine.setAttribute("x2", px); headLine.setAttribute("visibility", on ? "visible" : "hidden"); }
        let now = -1; items.forEach((it, i) => { if (on && it[0] <= t && (it[5] === undefined || it[5] > t) && ["ansage", "musik", "spot"].includes(it[1])) now = i; });
        [...list.children].forEach((li, i) => li.classList.toggle("now", i === now));
        if (now >= 0 && now !== shownRow && Date.now() - browsed > 4000) { const li = list.children[now]; flowBox.scrollTo({ top: li.offsetTop - flowBox.clientHeight / 3, behavior: calm.matches ? "auto" : "smooth" }); }
        shownRow = now;
      };
      scroller.addEventListener("scroll", () => { memory.left = scroller.scrollLeft; memory.pinned = scroller.scrollLeft + scroller.clientWidth > scroller.scrollWidth - 40; });
      observer = new ResizeObserver(() => draw()); observer.observe(scroller); memory.stop = () => observer.disconnect(); draw();
      // Live laeuft der Ablauf mit, solange man nicht selbst nach oben geblaettert hat
      if (mode && memory.flowEnd !== false) flowBox.scrollTop = flowBox.scrollHeight; else if (memory.flowTop) flowBox.scrollTop = memory.flowTop;
      if (memory.zoom > 1) scroller.scrollLeft = live && pinned !== false ? scroller.scrollWidth : left || 0;
  }

  // ---- Verwaltung ----
  const EVENTS = { login: tr`Angemeldet`, "login-password": tr`Passwort`, "login-totp": "TOTP-Code", "login-locked": tr`Anmeldung (gesperrt)`, logout: tr`Abgemeldet`, "logout-all": tr`Überall abgemeldet`, "list-change": tr`Liste geändert`, "lists-export": tr`Listen heruntergeladen`, "recording-open": tr`Aufnahme geöffnet`, "recording-delete": tr`Aufnahme gelöscht`, "live-listen": tr`Mitgehört`, "config-draft": tr`Entwurf gespeichert`, "config-discard": tr`Entwurf verworfen`, "config-publish": tr`Einrichtung veröffentlicht`, "config-export": tr`Einrichtung heruntergeladen`, code: "TOTP-Code", "sound-add": tr`Ansage hinzugefügt`, "sound-edit": tr`Ansage umbenannt`, "sound-delete": tr`Ansage gelöscht`, "system-save": tr`Land oder Löschfrist geändert`, switch: tr`Schalter umgelegt`, cleanup: tr`Automatisch gelöscht`, "clear-calls": tr`Anrufverlauf geleert`, "clear-recordings": tr`Alle Aufnahmen gelöscht`, "backup-export": tr`Sicherung heruntergeladen`, "sound-restore": tr`Ansage aus Sicherung`, "mail-save": tr`E-Mail eingestellt`, "mail-test": tr`Testnachricht verschickt`, "user-first": tr`Kerberos eingerichtet`, "user-invite": tr`Benutzer eingeladen`, "user-join": tr`Einladung angenommen`, "user-role": tr`Rolle geändert`, "user-remove": tr`Benutzer entfernt` };
  const STATES = { ok: tr`Verbunden`, unregistered: tr`Nicht angemeldet`, unreachable: tr`Gegenstelle antwortet nicht`, stopped: tr`Asterisk antwortet nicht` };
  const span = (sec) => sec < 60 ? `${sec} s` : sec < 3600 ? `${Math.floor(sec / 60)} min` : sec < 86400 ? `${Math.floor(sec / 3600)} h ${Math.floor(sec % 3600 / 60)} min` : `${Math.floor(sec / 86400)} d ${Math.floor(sec % 86400 / 3600)} h`;
  PAGES["/live/"] = livePage;
  PAGES["/admin/"] = (root) => {
    const body = h("div", { class: "fit admin" }); root.append(head(tr`Verwaltung`), body); body.append(empty(tr`Verbindung wird abgefragt …`));
    let gone = false; let first = true; const load = async () => { try { const d = await request("/api/admin"); if (!gone) { redraw(() => fill(d)); if (first) enter(); first = false; } } catch (err) { if (!gone) body.replaceChildren(empty(err.message)); } };
    const timer = setInterval(() => document.hidden || load(), 10000); leave = () => { gone = true; clearInterval(timer); }; load();
    // ---- Benutzer ----
    let people = null, latest = null;
    const loadPeople = () => request("/api/users").then((d) => { people = d; if (!gone && latest) redraw(() => fill(latest)); }).catch(() => {});
    if (!state || state.me.rights.includes("users")) loadPeople();
    const codeField = () => h("label", {}, "TOTP-Code", h("input", { name: "code", class: "code", inputmode: "numeric", autocomplete: "one-time-code", pattern: "[0-9 ]{6,7}", maxlength: 7, required: true }));
    const HELP = { verwalter: tr`darf alles, auch Benutzer und Einrichtung`, bedienung: tr`sieht Anrufe, hört Aufnahmen, pflegt die Listen`, ansicht: tr`sieht nur Anrufe` };
    const roleField = (role) => h("fieldset", {}, h("legend", {}, tr`Rolle`), h("div", { class: "checks" }, Object.entries(people.roles).map(([id, text]) => h("label", {}, h("input", { type: "radio", name: "role", value: id, checked: id === role, required: true }), h("span", {}, `${text}, ${HELP[id]}`)))));
    const act = async (action, values) => { const d = await request(`/api/users/${action}`, values); people = d; if (!gone && latest) redraw(() => fill(latest)); return d; };
    function inviteDialog(user) {
      dialog(user ? tr`${user.name} neu einladen` : tr`Benutzer einladen`, [
        h("p", { class: "dim" }, user ? tr`Das bisherige Passwort und der Schlüssel in der App gelten ab sofort nicht mehr.` : tr`Passwort und Authenticator-App richtet die Person selbst ein.`),
        user ? null : h("label", {}, tr`Benutzername`, h("input", { name: "name", required: true, minlength: 2, maxlength: 32, autocomplete: "off", autocapitalize: "none", spellcheck: "false" })), roleField(user?.role || "bedienung"), codeField()],
      async (form) => {
        const values = Object.fromEntries(form), name = user?.name || values.name.trim(), { token } = await act("invite", { ...values, name }), link = `${location.origin}/invite/${token}`;
        const input = h("input", { readonly: true, value: link, "aria-label": tr`Einladung`, onfocus: (e) => e.target.select() });
        const box = dialog(tr`Einladung für ${name}`, [h("p", {}, tr`Schick diesen Link auf einem sicheren Weg. Er gilt 48 Stunden, funktioniert einmal und wird nicht noch einmal angezeigt.`), input,
          h("button", { type: "button", class: "btn", onclick: () => navigator.clipboard.writeText(link).then(() => toast(tr`Link kopiert`), () => input.select()) }, icon("copy"), tr`Link kopieren`)], async () => {}, { label: tr`Fertig` });
        box.querySelector(".buttons .btn").remove();
      }, { label: tr`Einladen` });
    }
    // ---- Gefahrenbereich ----
    const clearDialog = (what, title, text, done) => dialog(title, [h("p", {}, text), h("p", {}, h("strong", {}, tr`Das lässt sich nicht rückgängig machen.`)), codeField()], async (form) => {
      const { count } = await request("/api/clear", { what, code: form.get("code") });
      if (what === "recordings" && current) stop();
      toast(done(count)); refresh(); load();
    }, { label: tr`Endgültig löschen`, danger: true });
    const dangerPanel = () => h("section", { class: "panel danger-zone", "data-right": "delete" }, h("header", {}, h("h2", {}, tr`Gefahrenbereich`)), h("ul", { class: "rows items" }, [
      [tr`Anrufverlauf leeren`, tr`Alle Anrufe mit ihren Details. Aufnahmen, Whitelist und Blacklist bleiben.`, () => clearDialog("calls", tr`Anrufverlauf leeren?`, tr`Alle Anrufe verschwinden aus dem Verlauf, auch ihre Details und die Zahlen auf der Übersicht.`, (n) => tr`${n} Anrufe gelöscht`)],
      [tr`Aufnahmen löschen`, tr`Alle Aufnahmen und alle Nachrichten auf der Voicemail.`, () => clearDialog("recordings", tr`Alle Aufnahmen löschen?`, tr`Alle Aufnahmen werden gelöscht, auch Nachrichten auf der Voicemail, die noch niemand gehört hat.`, (n) => tr`${n} Aufnahmen gelöscht`)],
    ].map(([title, text, act]) => h("li", {}, h("div", { class: "who" }, h("strong", {}, title), h("span", {}, text)), h("div", { class: "tools" }, h("button", { type: "button", class: "btn danger", "aria-label": title, onclick: act }, icon("trash"), tr`Löschen`))))));
    const roleDialog = (user) => dialog(tr`Rolle von ${user.name}`, [roleField(user.role), codeField()], async (form) => { await act("role", { ...Object.fromEntries(form), name: user.name }); toast(tr`Rolle geändert`); });
    const removeDialog = (user) => dialog(tr`${user.name} entfernen?`, [h("p", {}, tr`Der Zugang endet sofort, auch auf angemeldeten Geräten.`), codeField()], async (form) => { await act("remove", { code: form.get("code"), name: user.name }); toast(tr`${user.name} entfernt`); }, { label: tr`Entfernen`, danger: true });
    const peoplePanel = () => h("section", { class: "panel", "data-right": "users" }, h("header", {}, h("h2", {}, tr`Benutzer und Rollen`), iconButton("plus", tr`Benutzer einladen`, () => inviteDialog())), h("ul", { class: "rows items" }, people.users.map((u) => h("li", {},
      h("div", { class: "who" }, h("strong", {}, u.name), h("span", {}, `${people.roles[u.role]}${u.fixed ? tr`, aus der .env` : u.state === "active" ? "" : u.state === "invited" ? tr`, eingeladen` : tr`, Einladung abgelaufen`}`)),
      u.fixed || u.name === state?.me.name ? null : h("div", { class: "tools" }, iconButton("edit", tr`Rolle ändern`, () => roleDialog(u)), iconButton("undo", tr`Neu einladen, Passwort zurücksetzen`, () => inviteDialog(u)), iconButton("trash", tr`Entfernen`, () => removeDialog(u), "delete"))))));
    function history(d) {
      const W = Math.max(300, Math.min(1000, (body.querySelector(".history")?.clientWidth || body.clientWidth) - 34)), HH = 150, steps = W > 520 ? 4 : 2, now = Date.now() / 1000, from = Math.max(d.since, now - 86400), total = Math.max(now - from, 600), x = (t) => 44 + (t - from) / total * (W - 54);
      const pts = d.samples.filter((p) => p[0] >= from), top = Math.max(5, ...pts.map((p) => p[2] || 0)) * 1.2, y = (v) => 118 - v / top * 100, svg = s("svg", { viewBox: `0 0 ${W} ${HH}`, class: "chart", role: "img", "aria-label": tr`Verlauf der Antwortzeit` });
      for (const v of [0, top / 2, top]) { const l = s("text", { x: 38, y: y(v) + 4, "text-anchor": "end" }); l.textContent = Math.round(v); svg.append(s("line", { class: "grid", x1: 44, x2: W - 10, y1: y(v), y2: y(v) }), l); }
      for (let i = 0; i <= steps; i++) { const t = from + total * i / steps, l = s("text", { x: x(t), y: 142, "text-anchor": i === 0 ? "start" : i === steps ? "end" : "middle" }); l.textContent = time(new Date(t * 1000)); svg.append(l); }
      let path = "", pen = false; const w = Math.max(d.every / total * (W - 54), 2);
      pts.forEach((p) => { if (p[1] !== "ok") svg.append(s("rect", { class: "down", x: x(p[0]), y: 118, width: w, height: 5 })); if (p[2] === null) { pen = false; return; } path += `${pen ? "L" : "M"}${x(p[0]).toFixed(1)},${y(p[2]).toFixed(1)}`; pen = true; });
      svg.append(s("path", { class: "trace", d: path || "M0,0" })); return svg;
    }
    function fill(d) {
      latest = d;
      const ok = d.running && d.registered && d.reachable !== false, lamp = (on) => h("span", { class: `lamp ${on ? "on" : ""}` });
      const bad = d.samples.filter((p) => p[1] !== "ok").length, share = d.samples.length ? 100 - bad / d.samples.length * 100 : 0;
      const table = (heads, rows, name) => h("div", { class: "table-wrap", ...(name ? { "data-scroll": name, tabindex: 0, role: "region", "aria-label": name } : {}) }, h("table", {}, h("thead", {}, h("tr", {}, heads.map((x) => h("th", { scope: "col" }, x)))), h("tbody", {}, rows.map((row) => h("tr", {}, row.map((x) => h("td", {}, x)))))));
      body.replaceChildren(
        h("div", { class: "status" }, h("div", {}, h("dl", {}, h("dt", {}, onlyFritzbox(d) ? tr`Verbindung zur Fritzbox` : tr`Verbindung`), h("dd", { class: "line" }, lamp(ok), STATES[!d.running ? "stopped" : !d.registered ? "unregistered" : d.reachable === false ? "unreachable" : "ok"]))),
          cell(tr`Antwortzeit`, d.rtt === null ? "–" : `${d.rtt.toLocaleString(LOCALE)} ms`), cell(tr`Aktive Anrufe`, d.active), cell(tr`Verfügbar`, `${(Math.floor(share * 10) / 10).toLocaleString(LOCALE)} %`)),
        h("div", { class: "detail" }, h("div", { class: "stack" },
          h("section", { class: "panel" }, h("header", {}, h("h2", {}, tr`Antwortzeit in Millisekunden`), h("span", { class: "dim" }, tr`Seit ${day(new Date(d.since * 1000))}, ${time(new Date(d.since * 1000))}, höchstens 24 Stunden`)), h("div", { class: "history" }, history(d))),
          h("div", { class: "pair" },
          h("section", { class: "panel" }, h("header", {}, h("h2", {}, tr`Aktive Kanäle`)), d.channels.length ? table([tr`Dauer`, "Codec", tr`Empfangen`, tr`Verloren`, tr`Gesendet`, tr`Verloren`, "Jitter"], d.channels.map((c) => [c.up, c.codec.toUpperCase(), c.received, c.lost, c.sent, c.lostOut, `${c.jitter.toLocaleString(LOCALE)} ms`])) : empty(tr`Gerade wird nicht telefoniert.`)),
          h("section", { class: "panel" }, h("header", {}, h("h2", {}, tr`Zustandswechsel`)), table([tr`Zeit`, tr`Zustand`], d.changes.map((c) => { const t = new Date(c.time * 1000); return [`${day(t)}, ${t.toLocaleTimeString(LOCALE)}`, h("span", {}, lamp(c.state === "ok"), " ", STATES[c.state])]; }), tr`Zustandswechsel`))),
          h("section", { class: "panel flow-panel" }, h("header", {}, h("h2", {}, tr`Sicherheitsprotokoll`), h("button", { type: "button", class: "btn", onclick: () => dialog(tr`Überall abmelden?`, h("p", {}, tr`Alle Geräte müssen sich danach neu anmelden, auch dieses.`), async () => { await request("/api/logout-all", {}); location.assign("/login"); }, { label: tr`Überall abmelden`, danger: true }) }, icon("logout"), tr`Überall abmelden`)),
            d.security.audit.length ? table([tr`Zeit`, tr`Ereignis`, tr`Adresse`, tr`Einzelheiten`], d.security.audit.map((l) => { const t = new Date(l.time); return [`${day(t)}, ${t.toLocaleTimeString(LOCALE)}`, h("span", {}, lamp(l.success), " ", `${EVENTS[l.event] || l.event}${l.success ? "" : tr` abgelehnt`}`), l.client, h("span", { class: "what" }, [l.user && tr`Benutzer: ${l.user}`, l.target && tr`Betrifft: ${l.target}`, l.version && `Version ${l.version}`, l.event === "cleanup" ? tr`${l.file} Anrufe und Aufnahmen` : l.file, l.call, l.removed && tr`Entfernt: ${l.removed}`, l.added && tr`Eingetragen: ${l.added}`].filter(Boolean).join(" · "))]; }), tr`Sicherheitsprotokoll`) : empty(tr`Noch keine Einträge.`))),
          h("div", { class: "stack" }, h("section", { class: "panel" }, h("header", {}, h("h2", {}, "PJSIP")), facts([...d.lines.map((l) => [d.lines.length > 1 ? lineName(l.line) || tr`Anschluss ${l.line}` : tr`Anmeldung`, l.registered ? tr`Angemeldet${l.expires === null ? "" : tr`, erneuert in ${l.expires} s`}` : tr`Nicht angemeldet`]), ...(Object.keys(d.boxes).length ? Object.entries(d.boxes) : [["", null]]).map(([id, up]) => [Object.keys(d.boxes).length > 1 ? tr`${state?.boxes[id] || id} erreichbar` : tr`Erreichbar`, up === null ? tr`Noch nicht gemessen` : up ? tr`Ja` : tr`Nein`]), [state?.boxes[Object.keys(d.boxes)[0]] || tr`Fritzbox`, d.server], [tr`Benutzer`, d.user], ["Transport", d.transport], ["Codecs", d.codecs.map((c) => c.toUpperCase()).join(", ")]])),
            h("section", { class: "panel" }, h("header", {}, h("h2", {}, "Asterisk")), facts([["Version", d.version], [tr`Läuft seit`, d.running ? span(d.uptime) : tr`Läuft nicht`]])),
            h("section", { class: "panel" }, h("header", {}, h("h2", {}, tr`Sicherheit`)), facts([[tr`Angemeldete Geräte`, String(d.security.sessions)]])), people && peoplePanel(), dangerPanel())));
      body.querySelectorAll("td .lamp").forEach((l) => { l.style.display = "inline-block"; });
    }
  };

  // ---- Einrichtung: aktive Version, Entwurf, Versionen ----
  // Der Ablauf, der gerade bearbeitet wird. Bleibt beim Wechsel auf andere Seiten erhalten.
  let editing = null, trial = null, wantSwitch = false;
  addEventListener("beforeunload", (e) => { if (editing && (JSON.stringify(editing.flow) !== editing.before || editing.cases.length)) e.preventDefault(); });
  // ZIP ohne Kompression, wie Kerberos sie schreibt: {Name: Inhalt}
  function unzip(buffer) {
    const bytes = new Uint8Array(buffer), view = new DataView(buffer), out = {}, broken = () => { throw new Error(tr`Das ist keine Sicherung von Kerberos.`); };
    let end = bytes.length - 22; while (end >= 0 && view.getUint32(end, true) !== 0x06054b50) end--;
    if (end < 0) broken();
    try {
      for (let n = view.getUint16(end + 10, true), at = view.getUint32(end + 16, true); n > 0; n--) {
        if (view.getUint32(at, true) !== 0x02014b50 || view.getUint16(at + 10, true) !== 0) broken();
        const size = view.getUint32(at + 20, true), name = view.getUint16(at + 28, true), head = view.getUint32(at + 42, true), from = head + 30 + view.getUint16(head + 26, true) + view.getUint16(head + 28, true);
        out[new TextDecoder().decode(bytes.subarray(at + 46, at + 46 + name))] = bytes.subarray(from, from + size);
        at += 46 + name + view.getUint16(at + 30, true) + view.getUint16(at + 32, true);
      }
    } catch { broken(); }
    return out;
  }
  PAGES["/setup/"] = (root) => {
    const body = h("div", { class: "fit setup" }), file = h("input", { type: "file", accept: ".json,.zip,application/json,application/zip", hidden: true, onchange: () => { const f = file.files[0]; file.value = ""; if (f) importFile(f); } });
    let data = null, gone = false; leave = () => { gone = true; };
    const create = h("button", { type: "button", class: "primary", disabled: true, onclick: () => newFlow() }, icon("plus"), tr`Neuer Ablauf`);
    root.append(head(tr`Einrichtung`, h("a", { class: "btn", href: "/api/backup", download: "", title: tr`Einrichtung, Anruflisten und Ansagen` }, icon("download"), tr`Sicherung`),
      h("button", { type: "button", class: "btn", onclick: () => file.click() }, icon("upload"), tr`Einlesen`), create, file), body);
    body.append(empty(tr`Einrichtung wird geladen …`));
    request("/api/config").then((d) => { if (!gone) { take(d); enter(); if (wantSwitch && d.active) timeDialog(null, "manual"); wantSwitch = false; } }).catch((err) => { if (!gone) body.replaceChildren(empty(err.message)); });
    const take = (d) => { data = d; create.disabled = !d.active || now().flows.length >= 30; if (!gone) { redraw(editing ? editor : fill); if (editing) inspect(); } };
    async function send(action, values, message) { take(await request(`/api/config/${action}`, { stamp: data.draft?.stamp || "", ...values })); toast(message); }
    const saveDraft = (value, note, passwords = {}) => send("draft", { value, note, passwords }, tr`Entwurf gespeichert. Aktiv wird er erst mit Veröffentlichen.`);

    async function importFile(f) {
      try {
        if (/\.zip$/i.test(f.name)) return importBackup(unzip(await f.arrayBuffer()));
        if (f.size > 200 * 1024) throw new Error(tr`Die Datei ist zu groß.`);
        let value; try { value = JSON.parse(await f.text()); } catch { throw new Error(tr`Das ist keine Sicherung von Kerberos.`); }
        replacing(() => saveDraft(value, tr`Eingelesen aus ${f.name}`.slice(0, 60)));
      } catch (err) { toast(err.message); }
    }
    // Sicherung: erst die Ansagen, eine nach der anderen, dann die Listen, zuletzt die Einrichtung als Entwurf
    function importBackup(files) {
      const read = (name) => JSON.parse(new TextDecoder().decode(files[name]));
      let config, lists, sounds; try { config = read("kerberos.json"); lists = read("listen.json"); sounds = Object.entries(read("ansagen.json")); } catch { throw new Error(tr`Das ist keine Sicherung von Kerberos.`); }
      sounds.sort(([a], [b]) => a.localeCompare(b, "en", { numeric: true })); // Lieder Stueck fuer Stueck
      const numbers = ["whitelist", "blacklist"].reduce((sum, list) => sum + Object.keys(lists[list] || {}).length, 0), progress = h("p", { class: "dim", role: "status" });
      dialog(tr`Sicherung einlesen?`, [h("p", {}, tr`Darin sind ${sounds.length} Ansagen und Musikstücke, ${numbers} Nummern und die Einrichtung.`),
        h("p", {}, tr`Ansagen und Nummern kommen zu den vorhandenen dazu. Die Einrichtung wird zum Entwurf${data.draft ? tr` und ersetzt den jetzigen` : ""}, aktiv wird sie erst mit Veröffentlichen.`),
        h("p", { class: "dim" }, tr`Nicht enthalten sind Kennwörter, Aufnahmen, Benutzer und das Postfach.`), progress],
      async () => {
        const renamed = {}, songs = {}, base64 = (bytes) => { let text = ""; for (let i = 0; i < bytes.length; i += 32768) text += String.fromCharCode(...bytes.subarray(i, i + 32768)); return btoa(text); };
        for (const [i, [name, about]] of sounds.entries()) {
          progress.textContent = tr`Ansage ${i + 1} von ${sounds.length} …`;
          const song = songOf(name), parts = Object.fromEntries(["g722", "alaw", "ulaw"].map((codec) => [codec, files[`ansagen/${name}.${codec}`]]));
          if (!Object.values(parts).every(Boolean)) continue;
          const answer = await request("/api/sounds/restore", { name, label: about.label, text: about.text, set: songs[song], files: Object.fromEntries(Object.entries(parts).map(([codec, bytes]) => [codec, base64(bytes)])) });
          if (answer.name !== name) { renamed[name] = answer.name; if (song) songs[song] ??= Math.floor(Number(answer.name.split("-")[1]) / 100); }
        }
        progress.textContent = tr`Anruflisten und Einrichtung …`;
        accept(await request("/api/lists/import", { whitelist: lists.whitelist, blacklist: lists.blacklist }));
        // Gab es unter einem Namen hier schon etwas anderes, hat die Ansage einen neuen bekommen
        const names = (value) => Array.isArray(value) ? value.map(names) : renamed[value] || value;
        const follow = (value) => Array.isArray(value) ? value.map(follow) : value && typeof value === "object" ? Object.fromEntries(Object.entries(value).map(([k, v]) => [k, k === "sounds" || k === "sound" || (k === "items" && Array.isArray(v)) ? names(v) : follow(v)])) : value;
        await saveDraft(follow(config), tr`Aus einer Sicherung`);
      }, { label: tr`Einlesen` });
    }
    // Ein vorhandener Entwurf geht nie ohne Nachfrage verloren
    const replacing = (action) => data.draft ? dialog(tr`Entwurf ersetzen?`, h("p", {}, tr`Es gibt schon einen Entwurf. Seine Änderungen gehen dabei verloren.`), action, { label: tr`Ersetzen`, danger: true }) : action().catch((err) => toast(err.message));

    // Anschluesse und Haustelefone: jede Aenderung landet im Entwurf
    const now = () => structuredClone((data.draft || data.active).config);
    const noteOr = (text) => data.draft?.note || text;
    const field = (label, props, hint) => h("label", {}, label, h("input", { autocomplete: "off", ...props }), hint && h("small", { class: "dim" }, hint));
    function boxDialog() {
      dialog(tr`Adresse der Fritzbox`, field(tr`IP-Adresse`, { name: "address", required: true, maxlength: 15, placeholder: "192.168.178.1", value: now().fritzbox }, tr`In der Fritzbox unter Heimnetz, Netzwerk, Netzwerkeinstellungen.`),
        (form) => saveDraft({ ...now(), fritzbox: form.get("address").trim() }, noteOr(tr`Adresse der Fritzbox geändert`)), { label: tr`Als Entwurf speichern` });
    }
    const boxName = (config, id) => id ? config.boxes.find((x) => x.id === id)?.name || id : tr`Fritzbox`;
    // Auswahl der Gegenstelle, nur wenn es mehrere gibt
    const boxPick = (config, chosen, changed) => config.boxes.length ? h("label", {}, tr`Gegenstelle`, h("select", { name: "box", onchange: (e) => changed(e.target.value) }, [["", tr`Fritzbox`], ...config.boxes.map((x) => [x.id, x.name])].map(([id, text]) => h("option", { value: id, selected: id === chosen }, text)))) : null;
    function otherBoxDialog(other) {
      dialog(other ? tr`Gegenstelle bearbeiten` : tr`Gegenstelle hinzufügen`, [
        h("p", { class: "dim" }, tr`Eine andere Telefonanlage oder ein SBC in deinem Heimnetz. Richte dort ein Konto für Kerberos ein, das nicht nach draußen telefonieren darf.`),
        field("Name", { name: "name", required: true, maxlength: 60, placeholder: tr`Zum Beispiel Büroanlage`, value: other?.name }),
        field(tr`IP-Adresse`, { name: "address", required: true, maxlength: 15, placeholder: "192.168.178.20", value: other?.address }, tr`Sie muss immer gleich bleiben, an ihr erkennt Kerberos die Anlage.`),
      ], (form) => {
        const config = now(), entry = { id: other?.id || `g${crypto.getRandomValues(new Uint32Array(1))[0].toString(36)}`, name: form.get("name").trim().replace(/\s+/g, " "), address: form.get("address").trim() };
        config.boxes = other ? config.boxes.map((x) => x.id === other.id ? entry : x) : [...config.boxes, entry];
        return saveDraft(config, noteOr(other ? tr`Gegenstelle geändert` : tr`Gegenstelle hinzugefügt`));
      }, { label: tr`Als Entwurf speichern` });
    }
    function dropBox(other) {
      const config = now(), users = [...config.lines.filter((l) => l.box === other.id).map((l) => l.name || tr`Anschluss ${l.id}`), ...config.phones.filter((p) => p.box === other.id).map((p) => p.name)];
      if (users.length) return toast(tr`„${other.name}“ wird noch benutzt: ${users.join(", ")}.`);
      drop("boxes", other, tr`Gegenstelle entfernt`);
    }
    function lineDialog(line) {
      const stored = line && data.passwords.includes(line.password); // fehlt nach dem Einlesen auf einer anderen Anlage
      const config = now(), id = line?.id || [1, 2, 3, 4, 5].find((n) => !config.lines.some((l) => l.id === n));
      const fritz = h("div", {}, h("p", { class: "dim" }, tr`Jede Rufnummer braucht in der Fritzbox ein eigenes IP-Telefon, das nur auf diese Nummer reagiert.`),
        !config.fritzbox && field(tr`IP-Adresse der Fritzbox`, { name: "address", required: true, maxlength: 15, placeholder: "192.168.178.1" }));
      const choose = (box) => { fritz.hidden = Boolean(box); const address = fritz.querySelector("input"); if (address) address.disabled = Boolean(box); };
      choose(line?.box || "");
      dialog(line ? tr`Anschluss bearbeiten` : tr`Anschluss hinzufügen`, [boxPick(config, line?.box || "", choose), fritz,
        field("Name", { name: "name", maxlength: 60, placeholder: tr`Zum Beispiel die Rufnummer`, value: line?.name }, tr`Steht im Anrufverlauf.`),
        field(tr`Benutzername des IP-Telefons`, { name: "user", required: true, minlength: 2, maxlength: 32, autocapitalize: "none", spellcheck: "false", value: line?.user }),
        field(tr`Kennwort des IP-Telefons`, { name: "password", type: "password", required: !stored, maxlength: 128, autocomplete: "new-password", placeholder: stored ? tr`Leer lassen, um es zu behalten` : undefined }, tr`Lässt sich später nur ersetzen, nicht mehr anzeigen.`),
      ], (form) => {
        const entry = { id, name: form.get("name").trim().replace(/\s+/g, " "), user: form.get("user").trim(), password: line?.password || "", box: form.get("box") || "" }, password = form.get("password");
        config.lines = [...config.lines.filter((l) => l.id !== id), entry].sort((a, b) => a.id - b.id);
        if (form.get("address")) config.fritzbox = form.get("address").trim();
        return saveDraft(config, noteOr(line ? tr`Anschluss geändert` : tr`Anschluss hinzugefügt`), password ? { [id]: password } : {});
      }, { label: tr`Als Entwurf speichern` });
    }
    function phoneDialog(phone) {
      const config = now(), hint = h("small", { class: "dim" }), number = h("input", { autocomplete: "off", name: "number", required: true, maxlength: 5, value: phone?.number });
      const choose = (box) => {
        number.pattern = box ? "\\*\\*[1-689][0-9]{0,2}|[1-9][0-9]{1,3}" : "\\*\\*[1-689][0-9]{0,2}"; number.placeholder = box ? "21" : "**610"; number.title = box ? tr`Zwei bis vier Ziffern, ohne 0 am Anfang` : tr`Zum Beispiel **610`;
        hint.textContent = box ? tr`Die Nummer, unter der die andere Anlage das Telefon kennt.` : tr`In der Fritzbox unter Telefonie, Telefoniegeräte.`;
      };
      choose(phone?.box || "");
      dialog(phone ? tr`Haustelefon bearbeiten` : tr`Haustelefon hinzufügen`, [
        field("Name", { name: "name", required: true, maxlength: 60, value: phone?.name }), boxPick(config, phone?.box || "", choose), h("label", {}, tr`Interne Nummer`, number, hint),
      ], (form) => {
        const entry = { id: phone?.id || `t${crypto.getRandomValues(new Uint32Array(1))[0].toString(36)}`, name: form.get("name").trim().replace(/\s+/g, " "), number: form.get("number").trim(), box: form.get("box") || "" };
        const config = now();
        config.phones = phone ? config.phones.map((p) => p.id === phone.id ? entry : p) : [...config.phones, entry];
        return saveDraft(config, noteOr(phone ? tr`Haustelefon geändert` : tr`Haustelefon hinzugefügt`));
      }, { label: tr`Als Entwurf speichern` });
    }
    const drop = (key, item, note) => { const config = now();
      const by = { lines: "line", times: "time" }[key], users = by ? usedIn(config, (s) => s.type === "switch" && s.by === by && s.ways.some((w) => w.when === String(item.id))) : [];
      if (users.length) return toast(tr`Wird noch in einer Weiche benutzt: ${users.join(", ")}.`);
      const ringing = key === "phones" ? usedIn(config, (s) => s.type === "ring" && s.phones.includes(item.id)) : [];
      if (ringing.length) return toast(tr`„${item.name}“ klingelt noch in: ${ringing.join(", ")}.`);
      config[key] = config[key].filter((x) => x.id !== item.id);
      if (key === "lines") delete config.routes[item.id];
      if (key === "times") for (const rule of Object.values(config.routes)) for (const choice of Object.values(rule)) delete choice[item.id];
      saveDraft(config, noteOr(note)).catch((err) => toast(err.message)); };
    const item = (name, text, ...tools) => h("li", {}, h("div", { class: "who" }, h("strong", {}, name), h("span", {}, text)), h("div", { class: "tools" }, tools));
    function linesPanel() {
      const config = now();
      return h("section", { class: "panel" }, h("header", {}, h("h2", {}, tr`Anschlüsse`), config.lines.length < 5 && iconButton("plus", tr`Anschluss hinzufügen`, () => lineDialog())), h("ul", { class: "rows items" },
        item(tr`Fritzbox`, config.fritzbox || tr`Noch nicht eingetragen`, iconButton("edit", tr`Adresse der Fritzbox ändern`, boxDialog)),
        config.boxes.map((x) => item(x.name, x.address, iconButton("edit", tr`Gegenstelle bearbeiten`, () => otherBoxDialog(x)), iconButton("trash", tr`Gegenstelle entfernen`, () => dropBox(x), "delete"))),
        config.lines.map((l) => item(l.name || tr`Anschluss ${l.id}`, l.box ? tr`Benutzer ${l.user} an ${boxName(config, l.box)}` : tr`Benutzer ${l.user}`, iconButton("edit", tr`Anschluss bearbeiten`, () => lineDialog(l)), iconButton("trash", tr`Anschluss entfernen`, () => drop("lines", l, tr`Anschluss entfernt`), "delete")))),
        config.lines.length ? null : empty(tr`Ohne Anschluss kommen keine Anrufe an.`),
        config.boxes.length < 2 ? h("p", { class: "below" }, h("button", { type: "button", class: "btn small", onclick: () => otherBoxDialog() }, icon("plus"), tr`Weitere Gegenstelle`)) : null);
    }
    // ---- Regeln: je Anschluss und Liste ein Ablauf, zu bestimmten Zeiten ein anderer ----
    const CALLERS = { whitelist: "Whitelist", blacklist: "Blacklist", unbekannt: tr`Alle anderen` };
    const ruleName = (config, key) => key === "default" ? Object.keys(config.routes).length > 1 ? tr`Alle übrigen Nummern` : tr`Alle Nummern` : config.lines.find((l) => String(l.id) === key)?.name || tr`Anschluss ${key}`;
    const without = (config) => config.lines.filter((l) => !config.routes[l.id]);
    function ruleDialog(key, hint) {
      const config = now(), rule = config.routes[key] || config.routes.default, names = config.flows.map((f) => [f.id, f.name]);
      const choose = (list, time) => h("select", { name: `${list} ${time}`, "aria-label": `${CALLERS[list]}, ${time ? config.times.find((t) => t.id === time).name : tr`Sonst`}` }, [...(time ? [["", tr`Wie sonst`]] : []), ...names].map(([id, text]) => h("option", { value: id, selected: id === (rule[list][time] || "") }, text)));
      dialog(key ? tr`Regel für: ${ruleName(config, key)}` : tr`Eigene Regel für eine Nummer`, [
        hint && h("p", {}, hint),
        !key && h("label", {}, tr`Nummer`, h("select", { name: "line" }, without(config).map((l) => h("option", { value: l.id }, l.name || tr`Anschluss ${l.id}`)))),
        Object.entries(CALLERS).map(([list, text]) => h("fieldset", { class: "choices" }, h("legend", {}, text),
          config.times.map((t) => h("label", {}, t.name, choose(list, t.id))), h("label", {}, config.times.length ? tr`Sonst` : tr`Ablauf`, choose(list, "")))),
      ], (form) => {
        const rules = {};
        for (const list of Object.keys(CALLERS)) { rules[list] = {}; for (const time of ["", ...config.times.map((t) => t.id)]) { const flow = form.get(`${list} ${time}`); if (flow) rules[list][time] = flow; } }
        config.routes[key || form.get("line")] = rules;
        return saveDraft(config, noteOr(tr`Zuordnung geändert`));
      }, { label: tr`Als Entwurf speichern` }).classList.add("wide");
    }
    function rulesPanel() {
      const config = now(), flow = Object.fromEntries(config.flows.map((f) => [f.id, f.name])), keys = ["default", ...Object.keys(config.routes).filter((k) => k !== "default")];
      return h("section", { class: "panel" }, h("header", {}, h("h2", {}, tr`Wer erlebt was`), without(config).length && config.lines.length > 1 ? h("button", { type: "button", class: "btn", onclick: () => ruleDialog() }, icon("plus"), tr`Regel für eine Nummer`) : null),
        keys.map((key) => h("div", { class: "rule" }, h("div", { class: "rule-head" }, h("strong", {}, ruleName(config, key)), h("div", { class: "tools" }, iconButton("edit", tr`Regel bearbeiten`, () => ruleDialog(key)),
          key !== "default" && iconButton("trash", tr`Eigene Regel entfernen`, () => { const next = now(); delete next.routes[key]; saveDraft(next, noteOr(tr`Zuordnung geändert`)).catch((err) => toast(err.message)); }, "delete"))),
        h("div", { class: "table-wrap" }, h("table", {}, h("thead", {}, h("tr", {}, [tr`Anrufer`, ...config.times.map((t) => t.name), config.times.length ? tr`Sonst` : tr`Ablauf`].map((x) => h("th", { scope: "col" }, x)))),
          h("tbody", {}, Object.entries(CALLERS).map(([list, text]) => h("tr", {}, h("td", {}, text), config.times.map((t) => h("td", {}, config.routes[key][list][t.id] ? flow[config.routes[key][list][t.id]] : h("span", { class: "dim" }, tr`Wie sonst`))), h("td", {}, flow[config.routes[key][list][""]])))))))));
    }
    function timeDialog(entry, preset = "week") {
      const days = entry?.days || [1, 2, 3, 4, 5, 6, 7], ranges = h("div", { class: "ranges" });
      const KINDS = { week: tr`Jede Woche`, dates: tr`An bestimmten Tagen`, manual: tr`Von Hand, mit einem Schalter` };
      const dayBox = (name, text, value) => h("input", { type: "date", name, required: true, min: "2000-01-01", max: "2099-12-31", "aria-label": text, value });
      function addRange([first, last] = []) {
        const to = dayBox("last", tr`Letzter Tag`, last), from = dayBox("first", tr`Erster Tag`, first);
        from.addEventListener("change", () => { if (!to.value || to.value < from.value) to.value = from.value; });
        const row = h("div", { class: "range" }, from, h("span", {}, tr`bis`), to, iconButton("trash", tr`Zeitraum entfernen`, () => { if (ranges.children.length > 1) row.remove(); }, "delete"));
        ranges.append(row);
      }
      (entry?.ranges?.length ? entry.ranges : [undefined]).forEach((r) => addRange(r));
      const parts = {
        week: [h("div", { class: "span" }, field(tr`Von`, { name: "from", type: "time", required: true, value: entry?.from || "22:00" }), field(tr`Bis`, { name: "to", type: "time", required: true, value: entry?.to || "07:00" })),
          h("fieldset", {}, h("legend", {}, tr`Tage`), h("div", { class: "days" }, [tr`Mo`, tr`Di`, tr`Mi`, tr`Do`, tr`Fr`, tr`Sa`, tr`So`].map((text, i) => h("label", {}, h("input", { type: "checkbox", name: "day", value: i + 1, checked: days.includes(i + 1) }), text)))),
          h("p", { class: "dim" }, tr`Geht die Zeit über Mitternacht, zählt der Tag, an dem sie beginnt.`)],
        dates: [ranges, h("button", { type: "button", class: "btn", onclick: () => addRange() }, icon("plus"), tr`Weiterer Zeitraum`), h("p", { class: "dim" }, tr`Gilt an beiden Tagen und dazwischen, jeweils rund um die Uhr.`)],
        manual: [h("p", { class: "dim" }, tr`Nach dem Veröffentlichen steht der Schalter auf der Übersicht. Umlegen wirkt sofort und braucht keinen Code.`)],
      };
      const boxes = Object.entries(parts).map(([kind, content]) => [kind, h("fieldset", { class: "kind-box" }, content)]);
      const choose = (kind) => { for (const [k, box] of boxes) { box.hidden = box.disabled = k !== kind; } }; // disabled: ausgeblendete Pflichtfelder hielten das Speichern auf
      choose(entry?.kind || preset);
      dialog(entry ? tr`Zeit bearbeiten` : tr`Zeit hinzufügen`, [
        field("Name", { name: "name", required: true, maxlength: 60, placeholder: tr`Zum Beispiel Nacht`, value: entry?.name }),
        h("label", {}, tr`Wann`, h("select", { name: "kind", onchange: (e) => choose(e.target.value) }, Object.entries(KINDS).map(([kind, text]) => h("option", { value: kind, selected: kind === (entry?.kind || preset) }, text)))),
        boxes.map(([, box]) => box),
        h("p", { class: "dim" }, tr`Bei Überschneidungen gilt die obere.`),
      ], async (form) => {
        const kind = form.get("kind"), lasts = form.getAll("last");
        const value = { id: entry?.id || `z${crypto.getRandomValues(new Uint32Array(1))[0].toString(36)}`, name: form.get("name").trim().replace(/\s+/g, " "), kind,
          ...(kind === "week" ? { days: form.getAll("day").map(Number), from: form.get("from").slice(0, 5), to: form.get("to").slice(0, 5) } : kind === "dates" ? { ranges: form.getAll("first").map((first, i) => [first, lasts[i]]).sort((a, b) => a[0] < b[0] ? -1 : 1) } : {}) };
        const config = now();
        // Was seltener gilt, kommt nach oben, sonst ueberstimmte die Nacht den Feiertag
        const rank = (t) => ["manual", "dates", "week"].indexOf(t.kind);
        if (entry && entry.kind === kind) config.times = config.times.map((t) => t.id === entry.id ? value : t);
        else { config.times = config.times.filter((t) => t.id !== value.id); const at = config.times.findIndex((t) => rank(t) > rank(value)); config.times.splice(at < 0 ? config.times.length : at, 0, value); }
        await saveDraft(config, noteOr(entry ? tr`Zeit geändert` : tr`Zeit hinzugefügt`));
        // Ein Schalter bewirkt erst etwas, wenn ihm ein Ablauf zugeordnet ist
        if (!entry && kind === "manual") setTimeout(() => { if (!gone) ruleDialog("default", tr`„${value.name}“ ist angelegt. Wähle jetzt, was gelten soll, solange er an ist, und veröffentliche danach.`); });
      }, { label: tr`Als Entwurf speichern` });
    }
    // ---- Ablauf-Editor ----
    const newId = () => `a${crypto.getRandomValues(new Uint32Array(1))[0].toString(36)}`;
    function open(flow, fresh) { editing = { flow, before: fresh ? "" : JSON.stringify(flow), problems: [], hints: [], cases: [] }; if (trial) { trial.result = null; trial.when.flow = trial.when.flow && flow.id; } editor(); scrollTo(0, 0); body.querySelector("[name=flow-name]").focus({ preventScroll: true }); inspect(); }
    const openFlow = (id) => open(now().flows.find((f) => f.id === id));
    const freeName = (name) => { const used = now().flows.map((f) => f.name); let out = name, n = 2; while (used.includes(out)) out = `${name} ${n++}`; return out.slice(0, 60); };
    const copyFlow = (id) => { const flow = now().flows.find((f) => f.id === id); open({ ...flow, id: newId(), name: freeName(tr`${flow.name.slice(0, 48)}, Kopie`) }, true); };
    const newFlow = () => { if (editing) return toast(tr`Bitte erst den offenen Ablauf speichern oder schließen.`); open({ id: newId(), name: freeName(tr`Neuer Ablauf`), limit: 0, end: [], steps: [{ type: "pause", seconds: 1 }, ...(speech().length ? [{ type: "say", sounds: [firstSpeech()] }] : [])] }, true); };
    function dropFlow(id) {
      const config = now(), flow = config.flows.find((f) => f.id === id), users = Object.entries(config.routes).filter(([, rule]) => Object.values(rule).some((choice) => Object.values(choice).includes(id))).map(([key]) => ruleName(config, key));
      users.push(...usedIn({ flows: config.flows.filter((f) => f.id !== id) }, (s) => s.type === "flow" && s.flow === id));
      if (users.length) return toast(tr`„${flow.name}“ wird noch benutzt: ${users.join(", ")}. Bitte dort zuerst einen anderen Ablauf wählen.`);
      config.flows = config.flows.filter((f) => f.id !== id); saveDraft(config, noteOr(tr`Ablauf „${flow.name}“ gelöscht`.slice(0, 60))).catch((err) => toast(err.message));
    }
    const speech = () => data.sounds.filter((x) => x.kind === "ansage");
    const firstSpeech = () => speech()[0]?.name || "";
    const STEPS = {
      say: [tr`Abspielen`, "sound", tr`Ansagen oder eine Wiedergabeliste mit Musik und Spots`, () => ({ sounds: [firstSpeech()] })],
      ring: [tr`Haustelefon klingelt`, "calls", tr`Ruft Telefone im Haus an, bis jemand abhebt`, (c) => ({ phones: c.phones.slice(0, 1).map((p) => p.id), seconds: 60, list: "", busy: [] })],
      menu: [tr`Menü`, "menu", tr`Der Anrufer wählt mit einer Taste, wie es weitergeht`, () => ({ sound: firstSpeech(), seconds: 5, tries: 3, fallback: "", keys: { 1: [{ type: "say", sounds: [firstSpeech()] }] }, none: [], wrong: [] })],
      voicemail: ["Voicemail", "mic", tr`Signalton, dann nimmt sie eine Nachricht auf`, () => ({ seconds: 180 })],
      pause: ["Pause", "clock", tr`Stille`, () => ({ seconds: 1 })],
      repeat: [tr`Wiederholen`, "repeat", tr`Spielt die Bausteine darin mehrmals`, () => ({ times: 3, steps: [{ type: "say", sounds: [firstSpeech()] }] })],
      record: [tr`Aufzeichnen`, "mic", tr`Zeichnet den Anruf ab hier auf, nur nach einem Hinweis`, () => ({})],
      switch: [tr`Weiche`, "fork", tr`Verschiedene Wege nach Uhrzeit, Liste, Nummer oder Zufall`, () => ({ by: "random", ways: [{ when: 50, steps: [] }], else: [] })],
      flow: [tr`Anderer Ablauf`, "jump", tr`Weiter mit einem anderen Ablauf`, (c) => ({ flow: c.flows.find((f) => f.id !== editing.flow.id)?.id || "" })],
      hangup: [tr`Auflegen`, "hangup", tr`Beendet den Anruf an dieser Stelle`, () => ({})],
      back: [tr`Zurück zum Menü`, "undo", tr`Nur am Ende einer Taste`, () => ({})],
    };
    const kindOfStep = (step) => STEPS[step.type === "play" ? "say" : step.type];
    let inspectTimer, inspected = 0;
    // Prueft beim Server, waehrend man bearbeitet
    function inspect() {
      clearTimeout(inspectTimer);
      const mine = ++inspected, box = body.querySelector(".verdict"); if (box) box.dataset.state = "busy";
      inspectTimer = setTimeout(async () => {
        if (!editing || gone) return;
        try { const d = await request("/api/config/check", { value: merged() }); if (mine === inspected && editing && !gone) { editing.problems = d.problems; editing.hints = d.hints; verdict(); if (trial?.result) tryOut(); } } catch (err) { if (mine === inspected && !gone) { editing.problems = [err.message]; verdict(); } }
      }, 350);
    }
    function verdict() {
      const box = body.querySelector(".verdict"); if (!box) return; const bad = editing.problems; box.dataset.state = bad.length ? "bad" : "good";
      box.replaceChildren(...(bad.length ? [h("ul", { class: "problems" }, bad.map((x) => h("li", {}, x)))] : [h("span", {}, editing.hints.length ? tr`In Ordnung, aber:` : tr`Alles in Ordnung`), hintList(editing.hints)].filter(Boolean)));
      body.querySelector(".editor-save").disabled = bad.length > 0;
    }
    const merged = () => { const config = now(), i = config.flows.findIndex((f) => f.id === editing.flow.id); if (i < 0) config.flows.push(editing.flow); else config.flows[i] = editing.flow; config.cases.push(...editing.cases); return config; };
    const hintList = (hints) => hints.length ? h("ul", { class: "hints" }, hints.map((x) => h("li", {}, x))) : null;
    // ---- Probelauf: geht den Ablauf fuer einen gedachten Anruf durch ----
    async function tryOut() {
      const mine = trial, asked = ++trial.asked;
      try { const d = await request("/api/config/try", { value: merged(), when: trial.when }); if (trial !== mine || asked !== trial.asked || !editing || gone) return; trial.result = d; trial.error = ""; }
      catch (err) { if (trial !== mine || asked !== trial.asked || !editing || gone) return; trial.error = err.message; trial.result = null; }
      showTrial();
    }
    function showTrial() {
      const box = body.querySelector(".trial-result"); if (!box) return;
      const { result, error } = trial, ran = new Set((result?.trace || []).filter((t) => t.flow === editing.flow.id).map((t) => t.key));
      body.querySelectorAll(".block").forEach((el) => el.classList.toggle("ran", ran.has(el.dataset.key)));
      box.replaceChildren(...(error ? [h("p", { class: "error" }, error)] : result ? [h("p", {}, h("strong", {}, tr`Ergebnis: ${result.text}`)), h("ol", { class: "trace" }, result.trace.map((t) => h("li", {}, t.text))),
        h("button", { type: "button", class: "btn", onclick: caseDialog }, icon("check"), tr`Als Prüffall merken`)] : []));
    }
    function caseDialog() {
      const when = structuredClone(trial.when), { outcome, text } = trial.result;
      dialog(tr`Als Prüffall merken`, [field("Name", { name: "name", required: true, maxlength: 60, placeholder: tr`Zum Beispiel: Im Urlaub klingelt nichts` }), h("p", {}, tr`Erwartet wird: ${text}`), h("p", { class: "dim" }, tr`Kommt später etwas anderes heraus, warnt Kerberos vor dem Veröffentlichen. Gespeichert wird er zusammen mit dem Ablauf.`)],
        async (form) => { editing.cases.push({ id: newId(), name: form.get("name").trim().replace(/\s+/g, " "), when, expect: outcome }); inspect(); toast(tr`Gemerkt, bitte den Ablauf noch speichern`); }, { label: tr`Merken` });
    }
    function trialPanel(config) {
      const pad = (n) => String(n).padStart(2, "0"), d = new Date();
      if (!trial) trial = { open: false, asked: 0, result: null, error: "", when: { list: "unbekannt", line: "1", at: `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`, manual: [], keys: "", phones: "noanswer", dice: 50, flow: "" } };
      const w = trial.when, set = (key, value) => { w[key] = value; if (trial.result || trial.error) tryOut(); };
      if (config.lines.length && !config.lines.some((l) => String(l.id) === w.line)) w.line = String(config.lines[0].id);
      const choice = (label, key, options) => h("label", {}, label, h("select", { onchange: (e) => set(key, e.target.value) }, options.map(([value, text]) => h("option", { value, selected: value === w[key] }, text))));
      const switches = config.times.filter((t) => t.kind === "manual"), dice = inSteps(config.flows.flatMap((f) => [...f.steps, ...f.end]), (s) => s.type === "switch" && s.by === "random");
      const box = h("details", { class: "panel trial", open: trial.open, ontoggle: () => { trial.open = box.open; } }, h("summary", {}, tr`Ausprobieren`, h("small", { class: "dim" }, tr`Was erlebt ein Anrufer, ohne anzurufen`)),
        h("div", { class: "fields" }, choice(tr`Anrufer`, "list", Object.entries(CALLERS)), config.lines.length > 1 && choice(tr`Angerufene Nummer`, "line", config.lines.map((l) => [String(l.id), l.name || tr`Anschluss ${l.id}`])),
          h("label", {}, tr`Zeitpunkt`, h("input", { type: "datetime-local", required: true, value: w.at, onchange: (e) => { if (e.target.value) set("at", e.target.value.slice(0, 16)); } })),
          choice(tr`Haustelefone`, "phones", [["noanswer", tr`Niemand hebt ab`], ["answered", tr`Jemand hebt ab`], ["busy", tr`Besetzt`]]),
          h("label", {}, tr`Gedrückte Tasten`, h("input", { inputmode: "tel", maxlength: 20, pattern: "[0-9*#]*", autocomplete: "off", placeholder: "12", value: w.keys, onchange: (e) => set("keys", e.target.value.replace(/[^0-9*#]/g, "")) })),
          dice && h("label", {}, tr`Zufallszahl (1 bis 100)`, h("input", { type: "number", min: 1, max: 100, value: w.dice, onchange: (e) => set("dice", Math.min(100, Math.max(1, Math.round(Number(e.target.value)) || 1))) })),
          choice(tr`Beginnt mit`, "flow", [["", tr`Ablauf nach den Regeln`], [editing.flow.id, tr`diesem Ablauf`]]),
          switches.map((t) => h("label", { class: "check" }, h("input", { type: "checkbox", checked: w.manual.includes(t.id), onchange: (e) => set("manual", e.target.checked ? [...w.manual, t.id] : w.manual.filter((id) => id !== t.id)) }), tr`Schalter „${t.name}“ an`)),
          h("button", { type: "button", class: "primary", onclick: tryOut }, icon("play"), tr`Durchspielen`)),
        h("div", { class: "trial-result", role: "status", "aria-live": "polite" }), h("p", { class: "dim" }, tr`Der Probelauf misst keine Zeit. Die Höchstdauer wirkt nur, wo es sonst kein Ende gäbe.`));
      return box;
    }
    function casesPanel() {
      const config = now(), change = (cases, note) => saveDraft({ ...config, cases }, noteOr(note)).catch((err) => toast(err.message));
      return h("section", { class: "panel" }, h("header", {}, h("h2", {}, tr`Prüffälle`)), data.cases.length ? h("ul", { class: "rows items" }, data.cases.map((c) => h("li", {}, h("div", { class: "who" }, h("strong", {}, c.name), h("span", {}, c.when), h("span", { class: "line" }, h("span", { class: `lamp ${c.fine ? "on" : ""}` }), c.text)),
        h("div", { class: "tools" }, !c.fine && c.got && iconButton("check", tr`Neues Ergebnis ist richtig`, () => change(config.cases.map((x) => x.id === c.id ? { ...x, expect: c.got } : x), tr`Prüffall geändert`)),
          iconButton("trash", tr`Prüffall löschen`, () => change(config.cases.filter((x) => x.id !== c.id), tr`Prüffall gelöscht`), "delete"))))) : empty(tr`Im Ablauf-Editor unter Ausprobieren merkst du dir, was bei einem Anruf herauskommen soll. Kerberos prüft das vor jedem Veröffentlichen.`));
    }
    const closeEditor = () => { clearTimeout(inspectTimer); editing = null; hushTone(); fill(); scrollTo(0, 0); };
    function editor() {
      const config = now(), { flow } = editing; let dragged = null;
      const changed = () => inspect(), rebuild = (focus) => { redraw(editor); verdict(); inspect(); if (focus) body.querySelector(`[data-key="${focus}"]`)?.focus(); };
      const select = (label, options, object, key, again) => h("label", {}, label, h("select", { onchange: (e) => { object[key] = e.target.value; again ? rebuild() : changed(); } }, options.map(([value, text]) => h("option", { value, selected: value === object[key] }, text))));
      const number = (label, object, key, min, max, step = 1) => h("label", {}, label, h("input", { type: "number", min, max, step, required: true, value: object[key], oninput: (e) => { object[key] = e.target.value === "" ? null : Number(e.target.value); changed(); } }));
      const check = (label, on, set) => h("label", { class: "check" }, h("input", { type: "checkbox", checked: on, onchange: (e) => { set(e.target.checked); rebuild(); } }), label);
      const LISTS = config.lists.map((l) => [l.id, l.name]);
      const CHOICES = { time: config.times.map((x) => [x.id, x.name]), list: Object.entries(CALLERS), line: config.lines.map((l) => [String(l.id), l.name || tr`Anschluss ${l.id}`]) };
      // "Abspielen" ist entweder say (Ansagen) oder play (Wiedergabeliste)
      const become = (step, values) => { for (const key of Object.keys(step)) delete step[key]; Object.assign(step, values); rebuild(); };
      const source = (step) => h("label", {}, tr`Was`, h("select", { onchange: (e) => become(step, e.target.value === "say" ? { type: "say", sounds: [firstSpeech()] } : { type: "play", list: config.lists[0]?.id || "", amount: "pieces", count: 3 }) }, h("option", { value: "say", selected: step.type === "say" }, tr`Ansagen`), h("option", { value: "play", selected: step.type === "play" }, tr`Wiedergabeliste`)));
      const soundPick = (label, object, key, extra) => h("div", { class: "pick" }, select(label, [...(speech().some((x) => x.name === object[key]) ? [] : [[object[key], object[key] ? tr`${object[key]} (fehlt)` : tr`Bitte zuerst eine Ansage aufnehmen`]]), ...speech().map((x) => [x.name, x.notice ? tr`${x.label} (mit Hinweis)` : x.label])], object, key),
        iconButton("play", tr`Anhören`, (e) => { const button = e.currentTarget, face = (on) => button.replaceChildren(icon(on ? "stop" : "play")); playTone(button, async (context) => { const response = await fetch(`/api/sounds/file/${object[key]}`); if (!response.ok) throw new Error(); return context.decodeAudioData(await response.arrayBuffer()); }, () => face(false)); face(tone?.key === button); }), extra);
      const details = {
        say: (s) => [source(s), s.sounds.map((_, i) => soundPick(s.sounds.length > 1 ? tr`${i + 1}. Ansage` : tr`Ansage`, s.sounds, i, s.sounds.length > 1 && iconButton("close", tr`Diese Ansage entfernen`, () => { s.sounds.splice(i, 1); rebuild(); }))),
          s.sounds.length < 20 && h("button", { type: "button", class: "btn small", onclick: () => { s.sounds.push(s.sounds[s.sounds.length - 1]); rebuild(); } }, icon("plus"), tr`Weitere Ansage`)],
        play: (s) => [source(s), LISTS.length ? select(tr`Wiedergabeliste`, LISTS, s, "list") : h("p", { class: "dim" }, tr`Es gibt noch keine Wiedergabeliste. Leg sie unter Einrichtung an.`), select(tr`Wie lange`, [["pieces", tr`Anzahl Titel`], ["minutes", tr`Minuten`], ["endless", tr`Bis zur Höchstdauer`]], s, "amount", true), s.amount !== "endless" && number(s.amount === "pieces" ? tr`Titel` : tr`Minuten`, s, "count", 1, 100)],
        ring: (s) => [h("fieldset", { class: "phones" }, h("legend", {}, config.phones.length > 1 ? tr`Telefone, klingeln zugleich` : tr`Telefon`), config.phones.map((p) => check(p.name, s.phones.includes(p.id), (v) => { s.phones = config.phones.map((q) => q.id).filter((id) => id === p.id ? v : s.phones.includes(id)); }))),
          number(tr`Höchstens (Sekunden)`, s, "seconds", 10, 600), select(tr`Der Anrufer hört`, [["", tr`Freizeichen`], ...LISTS], s, "list"), check(tr`Eigener Weg, wenn besetzt ist`, s.busy.length > 0, (v) => { s.busy = v ? [{ type: "say", sounds: [firstSpeech()] }] : []; })],
        pause: (s) => [number(tr`Sekunden`, s, "seconds", 0.1, 60, 0.1)], voicemail: (s) => [number(tr`Längste Nachricht (Sekunden)`, s, "seconds", 10, 600)],
        record: () => [], back: () => [], hangup: () => [],
        flow: (s) => [select(tr`Ablauf`, [...(config.flows.some((f) => f.id === s.flow) ? [] : [["", tr`Bitte wählen`]]), ...config.flows.filter((f) => f.id !== flow.id).map((f) => [f.id, f.name])], s, "flow")],
        switch: (s) => [h("label", {}, tr`Entscheidet nach`, h("select", { onchange: (e) => { s.by = e.target.value; s.ways = [{ when: s.by === "random" ? 50 : CHOICES[s.by][0]?.[0] || "", steps: s.ways[0]?.steps || [] }]; rebuild(); } }, [["time", tr`Uhrzeit`], ["list", tr`Liste des Anrufers`], ["line", tr`Angerufener Nummer`], ["random", tr`Zufall`]].map(([v, text]) => h("option", { value: v, selected: v === s.by }, text)))),
          s.by !== "random" && !CHOICES[s.by].length && h("p", { class: "dim" }, s.by === "time" ? tr`Es gibt noch keine Zeiten, leg sie unter Einrichtung an.` : tr`Es gibt noch keinen Anschluss.`)],
        repeat: (s) => [s.times > 0 || s.times === null ? number(tr`Wie oft`, s, "times", 1, 50) : null, check(tr`Bis zur Höchstdauer`, s.times === 0, (v) => { s.times = v ? 0 : 3; })],
        menu: (s) => [soundPick(tr`Ansage im Menü`, s, "sound"), number(tr`Zeit für eine Taste (Sekunden)`, s, "seconds", 1, 30), number(tr`Versuche`, s, "tries", 1, 10), select(tr`Ohne Taste`, [["", tr`Eigener Weg`], ...Object.keys(s.keys).sort().map((k) => [k, tr`Wie Taste ${k}`])], s, "fallback", true)],
      };
      const within = (step) => [step.steps, step.busy, ...Object.values(step.keys || {}), step.none, step.wrong, ...(step.ways || []).map((w) => w.steps), step.else].filter(Boolean);
      const inside = (step, target) => step === target || within(step).some((l) => l.some((x) => inside(x, target)));
      // Ablegen: vor den Baustein, auf den man zieht, oder ans Ende der Liste
      const dropZone = (el, list, at) => {
        el.addEventListener("dragover", (e) => { if (!dragged || inside(dragged.list[dragged.index], list[at]) || (function holds(step) { return within(step).some((l) => l === list || l.some(holds)); })(dragged.list[dragged.index])) return; e.preventDefault(); e.stopPropagation(); el.classList.add("over"); });
        el.addEventListener("dragleave", () => el.classList.remove("over"));
        el.addEventListener("drop", (e) => { if (!el.classList.contains("over")) return; e.preventDefault(); e.stopPropagation(); const target = list[at], [step] = dragged.list.splice(dragged.index, 1); list.splice(target ? list.indexOf(target) : list.length, 0, step); dragged = null; rebuild(); });
      };
      function picker(list, inMenu) {
        const box = dialog(tr`Baustein hinzufügen`, h("div", { class: "kinds" }, Object.entries(STEPS).filter(([type]) => type !== "back" || inMenu).map(([type, [title, sign, text, make]]) => h("button", { type: "button", class: "kind", onclick: () => {
          const end = list[list.length - 1], final = end && (end.type === "menu" || end.type === "back" || end.type === "flow" || end.type === "hangup" || (end.type === "repeat" && end.times === 0) || end.amount === "endless"); // danach kommt nichts mehr
          list.splice(final ? list.length - 1 : list.length, 0, { type, ...make(config) }); box.close(); rebuild();
        } }, icon(sign), h("span", {}, h("strong", {}, title), h("small", {}, text))))), async () => {});
        box.classList.add("wide"); box.querySelector(".buttons .primary").remove();
      }
      const blocks = (list, path, inMenu) => {
        const add = h("button", { type: "button", class: "btn add", onclick: () => picker(list, inMenu) }, icon("plus"), tr`Baustein hinzufügen`); dropZone(add, list, list.length);
        return h("div", { class: "blocks" }, list.map((step, i) => {
          const key = `${path}.${i}`, [title, sign] = kindOfStep(step), swap = (to) => { [list[i], list[to]] = [list[to], list[i]]; rebuild(`${path}.${to}`); };
          const grip = h("div", { class: "grip", draggable: "true", title: tr`Ziehen zum Verschieben` }, icon(sign), h("strong", {}, title));
          const el = h("div", { class: `block is-${step.type}`, "data-key": key, tabindex: -1, role: "group", "aria-label": title }, h("div", { class: "block-head" }, grip, h("div", { class: "tools" },
            i > 0 && iconButton("up", tr`${title} nach oben`, () => swap(i - 1)), i < list.length - 1 && iconButton("down", tr`${title} nach unten`, () => swap(i + 1)),
            iconButton("copy", tr`${title} verdoppeln`, () => { list.splice(i + 1, 0, structuredClone(step)); rebuild(`${path}.${i + 1}`); }), iconButton("trash", tr`${title} entfernen`, () => { list.splice(i, 1); rebuild(); }, "delete"))),
            details[step.type](step).flat().some(Boolean) ? h("div", { class: "fields" }, details[step.type](step)) : null,
            step.steps && blocks(step.steps, `${key}.s`, false),
            step.busy?.length ? h("section", { class: "branch busy" }, h("div", { class: "block-head" }, h("strong", {}, tr`Wenn besetzt ist`)), blocks(step.busy, `${key}.b`, inMenu)) : null,
            step.keys && h("div", { class: "branches" }, Object.keys(step.keys).sort().map((k) => h("section", { class: "branch" }, h("div", { class: "block-head" },
              h("label", { class: "digit" }, tr`Taste`, h("select", { onchange: (e) => { const to = e.target.value; step.keys[to] = step.keys[k]; delete step.keys[k]; if (step.fallback === k) step.fallback = to; rebuild(); } }, [..."1234567890*#"].filter((d) => d === k || !step.keys[d]).map((d) => h("option", { value: d, selected: d === k }, d)))),
              Object.keys(step.keys).length > 1 && iconButton("trash", tr`Taste ${k} entfernen`, () => { delete step.keys[k]; if (step.fallback === k) step.fallback = ""; rebuild(); }, "delete")), blocks(step.keys[k], `${key}.k${k}`, true))),
              !step.fallback && h("section", { class: "branch" }, h("div", { class: "block-head" }, h("strong", {}, tr`Keine Taste nach ${step.tries || "den"} Versuchen`)), blocks(step.none, `${key}.n`, true), step.none.length ? null : h("p", { class: "dim" }, tr`Ohne Baustein legt die Anlage auf.`)),
              h("section", { class: "branch" }, h("div", { class: "block-head" }, h("strong", {}, tr`Falsche Taste`)), blocks(step.wrong, `${key}.w`, true), h("p", { class: "dim" }, tr`Danach kommt das Menü noch einmal.`)),
              Object.keys(step.keys).length < 12 && h("button", { type: "button", class: "btn add", onclick: () => { step.keys[[..."1234567890*#"].find((d) => !step.keys[d])] = [{ type: "say", sounds: [firstSpeech()] }]; rebuild(); } }, icon("plus"), tr`Weitere Taste`)),
            step.ways && h("div", { class: "branches" }, step.ways.map((way, w) => h("section", { class: "branch" }, h("div", { class: "block-head" },
              step.by === "random" ? h("label", { class: "digit" }, h("input", { type: "number", min: 1, max: 100, required: true, value: way.when, oninput: (e) => { way.when = e.target.value === "" ? null : Number(e.target.value); changed(); }, onchange: () => rebuild() }), tr`Prozent`)
                : h("label", { class: "digit wide" }, h("select", { "aria-label": tr`Wann`, onchange: (e) => { way.when = e.target.value; rebuild(); } }, CHOICES[step.by].filter(([id]) => id === way.when || !step.ways.some((x) => x.when === id)).map(([id, text]) => h("option", { value: id, selected: id === way.when }, text)))),
              step.ways.length > 1 && iconButton("trash", tr`Weg entfernen`, () => { step.ways.splice(w, 1); rebuild(); }, "delete")), blocks(way.steps, `${key}.v${w}`, inMenu), way.steps.length ? null : h("p", { class: "dim" }, tr`Ohne Baustein geht es nach der Weiche weiter.`))),
              h("section", { class: "branch" }, h("div", { class: "block-head" }, h("strong", {}, step.by === "random" ? tr`Sonst, ${Math.max(0, 100 - step.ways.reduce((sum, x) => sum + (x.when || 0), 0))} Prozent` : tr`Sonst`)), blocks(step.else, `${key}.e`, inMenu), step.else.length ? null : h("p", { class: "dim" }, tr`Ohne Baustein geht es nach der Weiche weiter.`)),
              (step.by === "random" ? step.ways.length < 8 : step.ways.length < CHOICES[step.by].length) && h("button", { type: "button", class: "btn add", onclick: () => { step.ways.push({ when: step.by === "random" ? Math.max(1, Math.floor((100 - step.ways.reduce((sum, x) => sum + (x.when || 0), 0)) / 2)) : CHOICES[step.by].find(([id]) => !step.ways.some((x) => x.when === id))[0], steps: [] }); rebuild(); } }, icon("plus"), tr`Weiterer Weg`)));
          grip.addEventListener("dragstart", (e) => { dragged = { list, index: i }; e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", title); el.classList.add("moving"); });
          grip.addEventListener("dragend", () => { dragged = null; el.classList.remove("moving"); });
          dropZone(el, list, i); return el;
        }), add);
      };
      const save = h("button", { type: "button", class: "primary editor-save", disabled: editing.problems.length > 0, onclick: async () => {
        flow.name = flow.name.trim().replace(/\s+/g, " "); save.disabled = true;
        try { const config = merged(), name = flow.name; const keep = editing; editing = null; try { await saveDraft(config, noteOr(tr`Ablauf „${name}“ bearbeitet`.slice(0, 60))); } catch (err) { editing = keep; throw err; } closeEditor(); } catch (err) { save.disabled = false; toast(err.message); }
      } }, tr`Als Entwurf speichern`);
      body.replaceChildren(h("section", { class: "panel editor-bar" }, h("div", { class: "fields" }, h("label", {}, tr`Name des Ablaufs`, h("input", { name: "flow-name", maxlength: 60, autocomplete: "off", value: flow.name, oninput: (e) => { flow.name = e.target.value.trim(); changed(); } })),
        check(tr`Höchstdauer begrenzen`, flow.limit > 0 || flow.limit === null, (v) => { flow.limit = v ? 600 : 0; if (!v) flow.end = []; }), flow.limit !== 0 && number(tr`Höchstdauer (Sekunden)`, flow, "limit", 30, 3600)),
      h("div", { class: "tools" }, h("button", { type: "button", class: "btn", onclick: () => JSON.stringify(flow) === editing.before && !editing.cases.length ? closeEditor() : dialog(tr`Änderungen verwerfen?`, h("p", {}, tr`Was du an „${flow.name}“ geändert hast, geht verloren.`), async () => closeEditor(), { label: tr`Verwerfen`, danger: true }) }, tr`Schließen`), save),
      h("div", { class: "verdict", role: "status", "aria-live": "polite" })),
      h("div", { class: "canvas", "data-scroll": "editor", tabindex: -1 }, trialPanel(config), blocks(flow.steps, "b", false), h("p", { class: "dim" }, tr`Danach legt die Anlage auf.`),
        flow.limit !== 0 && h("section", { class: "panel limit" }, h("header", {}, h("h2", {}, tr`Wenn die Höchstdauer erreicht ist`, h("small", { class: "dim" }, tr`Gilt nicht, während das Haustelefon klingelt oder jemand spricht. Ohne Baustein legt die Anlage auf.`))), blocks(flow.end, "e", false))));
      verdict(); showTrial();
    }

    // ---- Wiedergabelisten ----
    const nameOf = (sound) => data.sounds.find((x) => x.name === sound)?.label || sound;
    const songOf = (sound) => { const m = sound.match(/^(hold|song)-(\d+)$/); return m && `${m[1]}-${Math.floor(m[2] / 100)}`; };
    // Die Teile eines Lieds sind einzelne Titel, stehen in der Anzeige aber in einer Zeile
    function rowsOf(items) {
      const out = [];
      items.forEach((item, i) => { const song = item.length === 1 && songOf(item[0]), last = out[out.length - 1]; if (song && last?.song === song) last.count++; else out.push({ at: i, count: 1, song }); });
      return out;
    }
    const titleOf = (items, row) => row.song ? `${nameOf(items[row.at][0]).replace(/, Teil \d+$/, "")}${row.count > 1 ? tr`, ${row.count} Teile` : ""}` : items[row.at].map(nameOf).join(" + ");
    // Auswahl aller Tondateien; ein Lied bringt alle seine Teile mit
    function sources() {
      const groups = { Musik: [], Spots: [], Ansagen: [] }, songs = {};
      for (const x of data.sounds) { const song = songOf(x.name); if (song) (songs[song] ||= []).push(x.name); else groups[x.kind === "spot" ? "Spots" : "Ansagen"].push([x.name, x.label, [[x.name]]]); }
      for (const [id, parts] of Object.entries(songs)) { parts.sort((a, b) => a.split("-")[1] - b.split("-")[1]); groups.Musik.push([id, nameOf(parts[0]).replace(/, Teil \d+$/, ""), parts.map((n) => [n])]); }
      return groups;
    }
    function titles(items, redrawAll) {
      const box = h("div", { class: "titles" }), groups = sources(), draw = () => {
        const rows = rowsOf(items), move = (from, to) => { const a = rows[from], b = rows[to], part = items.splice(a.at, a.count); items.splice(to > from ? b.at + b.count - a.count : b.at, 0, ...part); draw(); };
        const pick = (label, done, kinds) => h("select", { "aria-label": label, onchange: (e) => { const [group, i] = e.target.value.split(":"); done(groups[group][i]); draw(); } }, h("option", { value: "" }, label), kinds.filter((g) => groups[g].length).map((g) => h("optgroup", { label: tr(g) }, groups[g].map(([, text], i) => h("option", { value: `${g}:${i}` }, text)))));
        box.replaceChildren(h("ol", {}, rows.map((row, i) => h("li", {}, h("span", {}, titleOf(items, row)), h("div", { class: "tools" },
          i > 0 && iconButton("up", tr`Nach oben`, () => move(i, i - 1)), i < rows.length - 1 && iconButton("down", tr`Nach unten`, () => move(i, i + 1)),
          iconButton("close", tr`Entfernen`, () => { items.splice(row.at, row.count); draw(); })),
          !row.song && items[row.at].length < 5 && pick(tr`Direkt danach …`, ([, , add]) => items[row.at].push(add[0][0]), ["Ansagen", "Spots"])))),
          Object.values(groups).some((g) => g.length) ? pick(tr`Titel hinzufügen …`, ([, , add]) => items.push(...structuredClone(add).slice(0, 100 - items.length)), ["Musik", "Spots", "Ansagen"]) : h("p", { class: "dim" }, tr`Dafür brauchst du zuerst Musik, Spots oder Ansagen, siehe Ansagen.`));
      };
      draw(); return box;
    }
    function listDialog(entry) {
      const list = entry ? structuredClone(entry) : { id: newId(), name: "", order: "songs", first: false, items: [], inserts: [] };
      const inserts = h("div", { class: "inserts" }), option = (value, text, on) => h("option", { value, selected: value === on }, text);
      const first = h("label", { class: "check", hidden: list.order !== "shuffle" }, h("input", { type: "checkbox", checked: list.first, onchange: (e) => { list.first = e.target.checked; } }), tr`Der erste Titel läuft immer zuerst`);
      const draw = () => inserts.replaceChildren(...list.inserts.map((insert, i) => h("fieldset", { class: "insert" }, h("legend", {}, tr`Dazwischen einstreuen`), h("div", { class: "fields" },
        h("label", {}, tr`Nach jedem wievielten Titel`, h("input", { type: "number", min: 1, max: 50, required: true, value: insert.every, oninput: (e) => { insert.every = Number(e.target.value); } })),
        h("label", {}, tr`Reihenfolge`, h("select", { onchange: (e) => { insert.order = e.target.value; } }, option("shuffle", tr`Zufällig`, insert.order), option("list", tr`Der Reihe nach`, insert.order), option("once", tr`Der Reihe nach, nur einmal`, insert.order))),
        iconButton("trash", tr`Einlage entfernen`, () => { list.inserts.splice(i, 1); draw(); }, "delete")), titles(insert.items))),
        list.inserts.length < 4 && h("button", { type: "button", class: "btn add", onclick: () => { list.inserts.push({ every: 1, order: "shuffle", items: [] }); draw(); } }, icon("plus"), tr`Etwas einstreuen`));
      draw();
      dialog(entry ? tr`Wiedergabeliste bearbeiten` : tr`Neue Wiedergabeliste`, [
        h("div", { class: "choices" }, field("Name", { name: "name", required: true, maxlength: 60, value: list.name }), h("label", {}, tr`Reihenfolge`, h("select", { onchange: (e) => { list.order = e.target.value; first.hidden = list.order !== "shuffle"; } }, option("songs", tr`Zufällig, Lieder am Stück`, list.order), option("shuffle", tr`Zufällig, alle Teile gemischt`, list.order), option("list", tr`Der Reihe nach`, list.order)))),
        h("fieldset", {}, h("legend", {}, tr`Titel`), titles(list.items)), first, inserts],
      (form) => {
        const config = now(); // frisch, sonst stuende sie nach einer Fehlermeldung doppelt darin
        list.name = form.get("name").trim().replace(/\s+/g, " ");
        config.lists = entry ? config.lists.map((l) => l.id === list.id ? list : l) : [...config.lists, list];
        return saveDraft(config, noteOr(tr`Liste „${list.name}“ ${entry ? tr`geändert` : tr`hinzugefügt`}`.slice(0, 60)));
      }, { label: tr`Als Entwurf speichern` }).classList.add("wide");
    }
    const inSteps = (steps, test) => steps.some((s) => test(s) || [s.steps, s.busy, ...Object.values(s.keys || {}), s.none, s.wrong, ...(s.ways || []).map((w) => w.steps), s.else].some((l) => l && inSteps(l, test)));
    const usedIn = (config, test) => config.flows.filter((f) => inSteps([...f.steps, ...f.end], test)).map((f) => f.name);
    function dropList(list) {
      const config = now(), users = usedIn(config, (s) => s.list === list.id);
      if (users.length) return toast(tr`„${list.name}“ wird noch benutzt: ${users.join(", ")}.`);
      drop("lists", list, tr`Liste „${list.name}“ gelöscht`.slice(0, 60));
    }
    function listsPanel() {
      const config = now();
      return h("section", { class: "panel" }, h("header", {}, h("h2", {}, tr`Wiedergabelisten`), config.lists.length < 30 && iconButton("plus", tr`Wiedergabeliste hinzufügen`, () => listDialog())), config.lists.length ? h("ul", { class: "rows items" },
        config.lists.map((l) => item(l.name, `${rowsOf(l.items).map((r) => titleOf(l.items, r)).join(", ").slice(0, 90)}${l.inserts.length ? tr`, mit Einlagen` : ""}`, iconButton("edit", tr`Liste bearbeiten`, () => listDialog(l)), iconButton("trash", tr`Liste löschen`, () => dropList(l), "delete")))) : empty(tr`Musik, Spots und Ansagen, die nacheinander laufen, zum Beispiel beim Warten.`));
    }
    function timesPanel(texts) {
      const config = now();
      return h("section", { class: "panel" }, h("header", {}, h("h2", {}, tr`Zeiten`), config.times.length < 10 && iconButton("plus", tr`Zeit hinzufügen`, () => timeDialog())), config.times.length ? h("ul", { class: "rows items" },
        config.times.map((t, i) => item(t.name, texts[i][1].slice(t.name.length + 2), iconButton("edit", tr`Zeit bearbeiten`, () => timeDialog(t)), iconButton("trash", tr`Zeit entfernen`, () => drop("times", t, tr`Zeit entfernt`), "delete")))) : empty(tr`Ohne Zeiten gilt rund um die Uhr dasselbe.`));
    }
    function mailDialog() {
      const { settings: m, password } = data.mail;
      dialog(tr`E-Mail bei Nachrichten und Aufnahmen`, [
        h("p", { class: "dim" }, tr`Bei jeder neuen Nachricht auf der Voicemail kommt eine E-Mail.`),
        h("label", { class: "check" }, h("input", { type: "checkbox", name: "on", checked: m.on || !m.host }), tr`E-Mail verschicken`),
        field(tr`An`, { name: "to", required: true, maxlength: 400, value: m.to.join(", "), placeholder: "du@example.org" }, tr`Mehrere Adressen mit Komma trennen.`),
        h("label", { class: "check" }, h("input", { type: "checkbox", name: "attach", checked: m.attach }), tr`Tondatei anhängen, bis etwa acht Minuten Länge`),
        h("label", { class: "check" }, h("input", { type: "checkbox", name: "hotline", checked: m.hotline }), tr`Auch bei Aufnahmen aus der Hotline`),
        h("fieldset", { class: "choices" }, h("legend", {}, tr`Postfach, das verschickt`), field(tr`Postausgangsserver (SMTP)`, { name: "host", required: true, maxlength: 200, autocapitalize: "none", placeholder: "smtp.example.org", value: m.host }),
          h("label", {}, "Port", h("select", { name: "port" }, [[465, "465 (TLS)"], [587, "587 (STARTTLS)"]].map(([v, text]) => h("option", { value: v, selected: v === m.port }, text)))),
          field(tr`Absenderadresse`, { name: "from", type: "email", required: true, maxlength: 200, value: m.from }), field(tr`Benutzername`, { name: "user", required: true, maxlength: 200, autocapitalize: "none", value: m.user, placeholder: tr`Oft die Adresse` })),
        field(tr`Kennwort`, { name: "password", type: "password", maxlength: 200, autocomplete: "new-password", placeholder: password ? tr`Leer lassen, um es zu behalten` : undefined }, tr`Viele Anbieter verlangen ein eigenes App-Kennwort. Es lässt sich nicht mehr anzeigen.`),
        h("label", {}, "TOTP-Code", h("input", { name: "code", class: "code", inputmode: "numeric", autocomplete: "one-time-code", pattern: "[0-9 ]{6,7}", maxlength: 7, required: true }))],
      async (form) => {
        const text = (k) => form.get(k).trim();
        take(await request("/api/mail/save", { code: form.get("code"), password: form.get("password"), value: { on: form.has("on"), attach: form.has("attach"), hotline: form.has("hotline"), host: text("host").toLowerCase(), port: Number(form.get("port")), user: text("user"), from: text("from"), to: text("to").split(/[,;\s]+/).filter(Boolean) } }));
        toast(tr`Gespeichert. Probier es mit einer Testnachricht aus.`);
      }).classList.add("wide");
    }
    function mailPanel() {
      const { settings: m, last } = data.mail;
      const test = h("button", { type: "button", class: "btn", "data-right": "publish", onclick: async () => { test.disabled = true; try { take(await request("/api/mail/test", {})); toast(tr`Testnachricht an ${m.to.join(", ")} verschickt`); } catch (err) { toast(err.message); test.disabled = false; } } }, tr`Testnachricht senden`);
      return h("section", { class: "panel" }, h("header", {}, h("h2", {}, tr`E-Mail bei Nachrichten und Aufnahmen`), h("span", { "data-right": "publish" }, iconButton("edit", tr`E-Mail einstellen`, mailDialog))), h("div", { class: "note-box" },
        h("p", {}, m.on ? `${m.hotline ? tr`Voicemail und Hotline` : "Voicemail"}: ${tr`Geht an ${m.to.join(", ")}${m.attach ? tr`, mit Tondatei` : ""}.`}` : tr`Ausgeschaltet.`),
        last && h("p", { class: last.ok ? "dim" : "error" }, last.ok ? tr`Zuletzt verschickt: ${when(last.time * 1000)}` : `${when(last.time * 1000)}: ${last.error}`), m.host ? test : null));
    }
    // ---- Land und Aufbewahrung: gelten sofort, ohne Entwurf ----
    const REGIONS = { 49: "DE", 43: "AT", 41: "CH", 423: "LI", 352: "LU", 32: "BE", 31: "NL", 33: "FR", 39: "IT", 34: "ES", 351: "PT", 44: "GB", 353: "IE", 45: "DK", 46: "SE", 47: "NO", 358: "FI", 48: "PL", 420: "CZ", 421: "SK", 36: "HU", 385: "HR", 386: "SI" };
    const regions = new Intl.DisplayNames(LOCALE, { type: "region" }), countryName = (code) => `${regions.of(REGIONS[code])} (+${code})`;
    const keepName = (days) => days ? tr`Nach ${days} Tagen` : tr`Nie`;
    function systemDialog() {
      const { keep, country, keeps, countries } = data.system;
      dialog(tr`Land und Löschfrist`, [
        h("label", {}, tr`Anrufe und Aufnahmen löschen`, h("select", { name: "keep" }, keeps.map((v) => h("option", { value: v, selected: v === keep }, keepName(v)))), h("small", { class: "dim" }, tr`Was älter ist, verschwindet innerhalb einer Stunde endgültig, auch Nachrichten auf der Voicemail.`)),
        h("label", {}, tr`Land`, h("select", { name: "country" }, countries.map((v) => [v, countryName(v)]).sort((a, b) => a[1].localeCompare(b[1], LOCALE)).map(([v, text]) => h("option", { value: v, selected: v === country }, text))), h("small", { class: "dim" }, tr`Für Nummern ohne Landesvorwahl.`)),
        h("label", {}, "TOTP-Code", h("input", { name: "code", class: "code", inputmode: "numeric", autocomplete: "one-time-code", pattern: "[0-9 ]{6,7}", maxlength: 7, required: true }))],
      async (form) => { take(await request("/api/system", { code: form.get("code"), value: { keep: Number(form.get("keep")), country: form.get("country") } })); toast(tr`Gespeichert`); refresh(); });
    }
    const systemPanel = () => h("section", { class: "panel" }, h("header", {}, h("h2", {}, tr`Land und Löschfrist`), h("span", { "data-right": "publish" }, iconButton("edit", tr`Land und Löschfrist ändern`, systemDialog))), h("ul", { class: "rows items" },
      item(tr`Anrufe und Aufnahmen löschen`, keepName(data.system.keep)), item(tr`Land`, countryName(data.system.country))));
    function phonesPanel() {
      const config = now();
      return h("section", { class: "panel" }, h("header", {}, h("h2", {}, tr`Haustelefone`), iconButton("plus", tr`Haustelefon hinzufügen`, () => phoneDialog())), h("ul", { class: "rows items" },
        config.phones.map((p) => item(p.name, p.box ? tr`${p.number} an ${boxName(config, p.box)}` : p.number, iconButton("edit", tr`Haustelefon bearbeiten`, () => phoneDialog(p)), config.phones.length > 1 && iconButton("trash", tr`Haustelefon entfernen`, () => drop("phones", p, tr`Haustelefon entfernt`), "delete")))));
    }

    // Zeilenweiser Vergleich je Abschnitt
    function difference(before, after) {
      const out = [], titles = [...new Set([...before, ...after].map((b) => b.title))], of = (blocks, title) => (blocks.find((b) => b.title === title)?.lines || []).map(([d, text]) => "\u2007".repeat(d * 2) + text);
      for (const title of titles) {
        const a = of(before, title), b = of(after, title), best = Array.from({ length: a.length + 1 }, () => new Array(b.length + 1).fill(0)), lines = [];
        for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--) best[i][j] = a[i] === b[j] ? best[i + 1][j + 1] + 1 : Math.max(best[i + 1][j], best[i][j + 1]);
        for (let i = 0, j = 0; i < a.length || j < b.length;) {
          if (i < a.length && j < b.length && a[i] === b[j]) { i++; j++; } else if (j >= b.length || (i < a.length && best[i + 1][j] >= best[i][j + 1])) lines.push(["gone", a[i++]]); else lines.push(["new", b[j++]]);
        }
        if (lines.length) out.push(h("li", {}, h("strong", {}, title), h("ul", {}, lines.map(([kind, text]) => h("li", { class: kind }, h("span", { class: "sr" }, kind === "new" ? tr`Neu: ` : tr`Entfällt: `), text.trim())))));
      }
      return out.length ? h("ul", { class: "changes" }, out) : h("p", { class: "dim" }, tr`Der Entwurf gleicht der aktiven Version.`);
    }
    function publishDialog() {
      dialog(tr`Entwurf veröffentlichen?`, [h("p", {}, tr`Die Änderungen gelten ab dem nächsten Anruf. Die jetzige Version bleibt erhalten und lässt sich zurückholen. Bei geänderten Anschlüssen wartet Kerberos bis zu 20 Sekunden auf die Anmeldung.`), hintList(data.hints),
        h("label", {}, "TOTP-Code", h("input", { name: "code", class: "code", inputmode: "numeric", autocomplete: "one-time-code", pattern: "[0-9 ]{6,7}", maxlength: 7, required: true }))],
      (form) => send("publish", { code: form.get("code") }, tr`Veröffentlicht, gilt ab dem nächsten Anruf`), { label: tr`Veröffentlichen` }).querySelector("[name=code]").focus();
    }
    const when = (iso) => { const t = new Date(iso); return tr`${day(t)}, ${time(t)} Uhr`; };
    const block = (b, ...tools) => h("section", { class: "panel" }, h("header", {}, h("h2", {}, b.title), tools.length ? h("div", { class: "tools" }, tools) : null), h("ol", { class: "steps" }, b.lines.map(([d, text]) => h("li", { class: `d${Math.min(d, 6)}` }, text))));
    function fill() {
      if (editing) return editor();
      const { active, draft, problems, versions } = data;
      if (!active) return body.replaceChildren(empty(tr`Die Einrichtung fehlt oder ist beschädigt. Ein Neustart des Asterisk-Containers legt sie neu an.`));
      const shownAbout = (draft || active).about, general = shownAbout.filter((b) => !b.flow && b.key !== "routes"), flows = shownAbout.filter((b) => b.flow);
      body.replaceChildren(draft ? h("section", { class: "panel draft" }, h("header", {}, h("h2", {}, tr`Entwurf, noch nicht aktiv`, h("small", { class: "dim" }, [draft.note, draft.user, when(draft.time)].filter(Boolean).join(" · "))),
        h("div", { class: "tools" }, h("button", { type: "button", class: "btn", onclick: () => dialog(tr`Entwurf verwerfen?`, h("p", {}, tr`Die aktive Version bleibt, wie sie ist.`), () => send("discard", {}, tr`Entwurf verworfen`), { label: tr`Verwerfen`, danger: true }) }, tr`Verwerfen`),
          h("button", { type: "button", class: "primary", "data-right": "publish", disabled: problems.length > 0, onclick: publishDialog }, tr`Veröffentlichen`))),
      h("div", { class: "area", "data-scroll": "changes", tabindex: 0, role: "region", "aria-label": tr`Änderungen` }, problems.length ? h("ul", { class: "problems" }, problems.map((x) => h("li", {}, x))) : null, hintList(data.hints), difference(active.about, draft.about))) : "",
      h("div", { class: "detail" }, h("div", { class: "stack", "data-scroll": "flows", tabindex: 0, role: "region", "aria-label": tr`Regeln und Abläufe` }, rulesPanel(), flows.map((b) => block(b, iconButton("edit", tr`Ablauf bearbeiten`, () => openFlow(b.flow)), iconButton("copy", tr`Ablauf kopieren`, () => copyFlow(b.flow)), iconButton("trash", tr`Ablauf löschen`, () => dropFlow(b.flow), "delete")))),
        h("div", { class: "stack", "data-scroll": "general", tabindex: 0, role: "region", "aria-label": tr`Allgemeines und Versionen` }, general.map((b) => b.key === "times" ? timesPanel(b.lines) : b.key === "cases" ? casesPanel() : b.key === "lines" ? linesPanel() : b.key === "phones" ? phonesPanel() : b.key === "lists" ? listsPanel() : block(b)), mailPanel(), systemPanel(),
          h("section", { class: "panel" }, h("header", {}, h("h2", {}, tr`Versionen`)), h("ul", { class: "rows versions" }, versions.map((v) => h("li", {}, h("div", { class: "who" }, h("strong", {}, `Version ${v.version}`, v.version === active.version ? h("span", { class: "badge whitelist" }, tr`Aktiv`) : null), h("span", {}, when(v.time), v.user && ` · ${v.user}`), v.note && h("span", { class: "note" }, v.note)),
            v.version === active.version ? null : iconButton("undo", tr`Version ${v.version} als Entwurf zurückholen`, () => replacing(() => send("restore", { version: v.version }, tr`Version ${v.version} ist jetzt der Entwurf`))))))))));
    }
  };

  // ---- Ansagen: anhoeren, aufnehmen, hochladen ----
  const SOUND_RATE = 16000, SOUND_MAX = 120, SONG_MAX = 200, PIECE = 11; // Sekunden
  let tone = null;
  function hushTone() { const t = tone; tone = null; if (t) { t.source.onended = null; try { t.source.stop(); } catch {} t.context.close(); t.done(); } }
  // Spielt einmal ab; erneutes Druecken beendet
  async function playTone(key, load, done) {
    const same = tone?.key === key; hushTone(); if (same) return;
    audio.pause(); hush();
    const context = new AudioContext(), source = context.createBufferSource(), mine = { key, context, source, done }; tone = mine;
    try { source.buffer = await load(context); } catch { if (tone === mine) hushTone(); return toast(tr`Die Ansage lässt sich nicht abspielen.`); }
    if (tone !== mine) return;
    source.connect(context.destination); source.onended = hushTone; source.start();
  }
  // Mono, 16 kHz, Stille am Rand weg, so laut wie die mitgelieferten Ansagen
  async function prepareTone(bytes, music) {
    let decoded; try { decoded = await new OfflineAudioContext(1, 1, SOUND_RATE).decodeAudioData(bytes); } catch { throw new Error(tr`Diese Datei enthält keinen lesbaren Ton.`); }
    let data = new Float32Array(decoded.length);
    for (let c = 0; c < decoded.numberOfChannels; c++) decoded.getChannelData(c).forEach((v, i) => { data[i] += v / decoded.numberOfChannels; });
    if (music) {
      if (data.length > SONG_MAX * SOUND_RATE) { // leise ausblenden statt mitten im Takt abbrechen
        data = data.slice(0, SONG_MAX * SOUND_RATE); const fade = 4 * SOUND_RATE;
        for (let i = 1; i <= fade; i++) data[data.length - i] *= i / fade;
      }
      if (data.length < 10 * SOUND_RATE) throw new Error(tr`Zu kurz, mindestens zehn Sekunden.`);
      return loudness(data, 0.079); // -22 dB wie die mitgelieferte Musik
    }
    const size = SOUND_RATE / 50, levels = [];
    for (let i = 0; i < data.length; i += size) { let sum = 0; const end = Math.min(i + size, data.length); for (let k = i; k < end; k++) sum += data[k] ** 2; levels.push(Math.sqrt(sum / (end - i))); }
    const limit = Math.max(0.002, levels.reduce((a, b) => Math.max(a, b), 0) * 0.06), first = levels.findIndex((v) => v > limit), last = levels.findLastIndex((v) => v > limit);
    if (first < 0) throw new Error(tr`Es ist nichts zu hören. Ist das richtige Mikrofon eingestellt?`);
    data = data.slice(Math.max(0, first - 5) * size, (last + 13) * size);
    if (data.length > SOUND_MAX * SOUND_RATE) throw new Error(tr`Zu lang, höchstens zwei Minuten.`);
    if (data.length < SOUND_RATE * 0.3) throw new Error(tr`Zu kurz.`);
    return loudness(data, 0.106); // -19,5 dB
  }
  function loudness(data, goal) {
    const rms = Math.sqrt(data.reduce((sum, v) => sum + v * v, 0) / data.length); if (rms < 0.0005) throw new Error(tr`Es ist nichts zu hören.`); const gain = Math.min(goal / rms, 30);
    return data.map((v) => { const x = v * gain, a = Math.abs(x); return a <= 0.5 ? x : Math.sign(x) * (0.5 + 0.2 * Math.tanh((a - 0.5) / 0.2)); });
  }
  function toneFile(data) {
    const bytes = new Uint8Array(44 + data.length * 2), view = new DataView(bytes.buffer), word = (at, text) => [...text].forEach((c, i) => { bytes[at + i] = c.charCodeAt(0); });
    word(0, "RIFF"); view.setUint32(4, 36 + data.length * 2, true); word(8, "WAVEfmt "); view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
    view.setUint32(24, SOUND_RATE, true); view.setUint32(28, SOUND_RATE * 2, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true); word(36, "data"); view.setUint32(40, data.length * 2, true);
    data.forEach((v, i) => view.setInt16(44 + i * 2, Math.round(v * 32767), true));
    let text = ""; for (let i = 0; i < bytes.length; i += 32768) text += String.fromCharCode(...bytes.subarray(i, i + 32768));
    return btoa(text);
  }
  PAGES["/sounds/"] = (root) => {
    root.classList.add("fill");
    const list = h("section", { class: "panel", "data-scroll": "list", tabindex: 0, "aria-label": tr`Ansagen` }), file = h("input", { type: "file", accept: "audio/*", hidden: true, onchange: () => { const f = file.files[0]; file.value = ""; if (f) soundDialog(f); } });
    let sounds = null, gone = false; leave = () => { gone = true; hushTone(); };
    root.append(head(tr`Ansagen`, h("button", { type: "button", class: "btn", onclick: () => file.click() }, icon("upload"), tr`Hochladen`), h("button", { type: "button", class: "primary", onclick: () => soundDialog() }, icon("mic"), tr`Aufnehmen`), file),
      h("div", { class: "filters" }, searchBox(tr`Name oder Text suchen`)), list);
    list.append(empty(tr`Ansagen werden geladen …`));
    const take = (d) => { sounds = d.sounds; if (!gone) update(); };
    request("/api/sounds").then((d) => { take(d); if (!gone) enter(); }).catch((err) => { if (!gone) list.replaceChildren(empty(err.message)); });
    const GROUPS = [[tr`Ansagen`, (x) => x.kind === "ansage"], ["Spots", (x) => x.kind === "spot"], [tr`Musik`, (x) => x.kind === "musik"]];
    // Die Stuecke eines Lieds stehen in einer Zeile
    const joined = () => { const out = [], sets = {}; for (const x of sounds) { const m = x.kind === "musik" && x.name.match(/^(hold|song)-(\d+)$/); if (!m) { out.push(x); continue; } const key = `${m[1]}-${Math.floor(m[2] / 100)}`; if (!sets[key]) { sets[key] = { ...x, name: key, label: x.label.replace(/, Teil \d+$/, ""), seconds: 0, parts: [] }; out.push(sets[key]); } const all = sets[key]; all.parts.push(x.name); all.seconds += x.seconds; all.used = [...new Set([...all.used, ...x.used])]; } for (const x of Object.values(sets)) x.parts.sort((a, b) => a.split("-")[1] - b.split("-")[1]); return out; };
    const face = (button, on) => { button.replaceChildren(icon(on ? "stop" : "play")); button.title = on ? tr`Beenden` : tr`Anhören`; button.setAttribute("aria-label", button.title); };
    function soundButton(x) {
      const button = iconButton(tone?.key === x.name ? "stop" : "play", tr`Anhören`, () => {
        playTone(x.name, async (context) => {
          const buffers = await Promise.all((x.parts || [x.name]).map(async (name) => { const response = await fetch(`/api/sounds/file/${name}`); if (!response.ok) throw new Error(); return context.decodeAudioData(await response.arrayBuffer()); }));
          const whole = context.createBuffer(1, buffers.reduce((n, b) => n + b.length, 0), context.sampleRate); let at = 0; for (const b of buffers) { whole.copyToChannel(b.getChannelData(0), 0, at); at += b.length; } return whole;
        }, () => { if (!gone) update(); });
        face(button, tone?.key === x.name);
      }, "play");
      return button;
    }
    function soundDialog(source) {
      let data = null, recorder = null, stream = null, timer = null, closed = false, last = null;
      const cut = (all) => { const count = Math.max(2, Math.round(all.length / SOUND_RATE / PIECE)), size = Math.ceil(all.length / count); return Array.from({ length: count }, (_, i) => all.subarray(i * size, (i + 1) * size)); };
      const kindOf = () => box.querySelector("[name=kind]").value;
      const state = h("p", { class: "dim", role: "status" }), listenTo = h("button", { type: "button", class: "btn", hidden: true }, icon("play"), tr`Anhören`), meter = h("progress", { max: 1, value: 0, hidden: true, "aria-label": tr`Lautstärke` });
      const record = h("button", { type: "button", class: "btn" }, icon("mic"), tr`Aufnahme starten`);
      const show = (on) => listenTo.replaceChildren(icon(on ? "stop" : "play"), on ? tr`Beenden` : tr`Anhören`);
      listenTo.onclick = () => { playTone("neu", async (context) => { const buffer = context.createBuffer(1, data.length, SOUND_RATE); buffer.copyToChannel(data, 0); return buffer; }, () => show(false)); show(tone?.key === "neu"); };
      const ready = () => { const go = box.querySelector(".buttons .primary"); if (go) go.disabled = !data; };
      async function use(blob) {
        state.textContent = tr`Wird vorbereitet …`; data = null; ready();
        last = blob; const music = kindOf().startsWith("musik");
        try { data = await prepareTone(await blob.arrayBuffer(), music); state.textContent = music ? tr`Fertig, ${clock(data.length / SOUND_RATE)} lang, wird in ${cut(data).length} Stücke geteilt.` : tr`Fertig, ${clock(data.length / SOUND_RATE)} lang. Stille am Rand ist entfernt, die Lautstärke angepasst.`; } catch (err) { state.textContent = err.message; }
        if (!closed) { listenTo.hidden = !data; ready(); }
      }
      const release = () => { clearInterval(timer); stream?.getTracks().forEach((t) => t.stop()); stream = null; meter.hidden = true; };
      record.onclick = async () => {
        if (recorder?.state === "recording") return recorder.stop();
        hushTone(); hush(); audio.pause(); record.disabled = true;
        try {
          stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: false, noiseSuppression: true, autoGainControl: true } });
        } catch (err) { record.disabled = false; state.textContent = err.name === "NotAllowedError" ? tr`Der Browser darf das Mikrofon nicht benutzen. Bitte in den Einstellungen der Seite erlauben.` : tr`Kein Mikrofon gefunden.`; return; }
        if (closed) return release();
        const chunks = [], context = new AudioContext(), look = context.createAnalyser(), wave = new Float32Array(look.fftSize); context.createMediaStreamSource(stream).connect(look);
        recorder = new MediaRecorder(stream); const began = Date.now(); data = null; listenTo.hidden = true; ready();
        recorder.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
        recorder.onstop = () => { release(); context.close(); record.replaceChildren(icon("mic"), tr`Neu aufnehmen`); if (!closed) use(new Blob(chunks, { type: recorder.mimeType })); };
        recorder.start(); record.disabled = false; record.replaceChildren(icon("stop"), tr`Aufnahme beenden`); meter.hidden = false;
        timer = setInterval(() => { const sec = (Date.now() - began) / 1000; look.getFloatTimeDomainData(wave); meter.value = Math.min(1, Math.sqrt(wave.reduce((a, v) => a + v * v, 0) / wave.length) * 5); state.textContent = tr`Aufnahme läuft, ${clock(sec)}`; if (sec >= SOUND_MAX) recorder.stop(); }, 100);
      };
      const box = dialog(source ? tr`Ansage hochladen` : tr`Ansage aufnehmen`, [
        h("div", { class: "booth" }, !source && record, listenTo, meter, state),
        h("label", {}, tr`Art`, h("select", { name: "kind", onchange: () => { if (last) use(last); } }, [["ansage", tr`Ansage`], ["hinweis", tr`Ansage mit Hinweis auf die Aufzeichnung`], ["spot", "Spot"], ...(source ? [["musik", tr`Musik`]] : [])].map(([value, text]) => h("option", { value }, text)))),
        h("label", {}, "Name", h("input", { name: "label", required: true, maxlength: 60, autocomplete: "off", value: source ? source.name.replace(/\.\w+$/, "").slice(0, 60) : undefined })),
        h("label", {}, "Text", h("textarea", { name: "text", rows: 3, maxlength: 1000, placeholder: tr`Was ist zu hören? Steht später in den Anrufdetails.` })),
      ], async (form) => {
        const values = Object.fromEntries(form);
        if (!values.kind.startsWith("musik")) take(await request("/api/sounds/add", { ...values, audio: toneFile(data) }));
        else {
          const parts = cut(data), made = []; let set;
          try { for (const [i, part] of parts.entries()) {
            state.textContent = tr`Stück ${i + 1} von ${parts.length} wird gespeichert …`;
            const answer = await request("/api/sounds/add", { ...values, label: `${values.label.slice(0, 48)}, Teil ${i + 1}`, set, audio: toneFile(part) });
            made.push(answer.name); set ??= Math.floor(Number(answer.name.split("-")[1]) / 100); if (i === parts.length - 1) take(answer);
          } } catch (err) { // kein halbes Lied zuruecklassen
            for (const name of made.reverse()) await request("/api/sounds/delete", { name }).then(take, () => {});
            throw err;
          }
        }
        toast(tr`Gespeichert. Einsetzen kannst du sie unter Einrichtung.`);
      });
      box.addEventListener("close", () => { closed = true; if (recorder?.state === "recording") recorder.stop(); release(); if (tone?.key === "neu") hushTone(); });
      ready(); if (source) use(source); else state.textContent = tr`Am besten in einem ruhigen Raum, eine Handbreit vom Mikrofon entfernt.`;
    }
    const editSound = (x) => dialog(tr`Ansage bearbeiten`, [h("label", {}, "Name", h("input", { name: "label", required: true, maxlength: 60, autocomplete: "off", value: x.label })), (() => { const area = h("textarea", { name: "text", rows: 4, maxlength: 1000 }); area.value = x.text; return h("label", {}, "Text", area); })()],
      async (form) => {
        const { label, text } = Object.fromEntries(form), parts = x.parts || [x.name];
        for (const [i, name] of parts.entries()) { const answer = await request("/api/sounds/edit", { name, text, label: x.parts ? `${label.trim().slice(0, 48)}, Teil ${i + 1}` : label }); if (i === parts.length - 1) take(answer); }
        toast(tr`Gespeichert`);
      });
    const removeSound = (x) => x.used.length ? toast(tr`Wird noch benutzt: ${x.used.join(", ")}. Bitte zuerst dort ersetzen und veröffentlichen.`) : dialog(x.parts ? tr`Musik löschen?` : tr`Ansage löschen?`, h("p", {}, tr`${x.label}. Das lässt sich nicht rückgängig machen. Ältere Versionen der Einrichtung, die sie benutzen, lassen sich danach nicht mehr veröffentlichen, und in alten Anrufdetails fehlt sie.`),
      async () => { for (const name of [...(x.parts || [x.name])].reverse()) take(await request("/api/sounds/delete", { name })); toast(x.parts ? tr`Musik gelöscht` : tr`Ansage gelöscht`); }, { label: tr`Löschen`, danger: true });
    return () => {
      if (!sounds) return;
      const found = joined().filter((x) => matches(x.label, x.text, x.name)), out = [];
      for (const [title, test] of GROUPS) {
        const some = found.filter(test); if (!some.length) continue;
        out.push(h("div", { class: "group" }, title), h("ul", { class: "rows" }, some.map((x) => h("li", { class: "row-sound" }, soundButton(x),
          h("div", { class: "who" }, h("strong", {}, x.label), x.text && h("span", {}, x.text), h("small", { class: "dim" }, [x.used.length ? tr`Zu hören in: ${x.used.join(", ")}` : tr`Nicht verwendet`, x.notice && tr`Hinweis auf die Aufzeichnung`].filter(Boolean).join(" · "))),
          h("span", { class: "num dim" }, clock(Math.max(1, Math.round(x.seconds)))),
          h("div", { class: "tools" }, iconButton("edit", tr`Name und Text bearbeiten`, () => editSound(x)), iconButton("trash", tr`Löschen`, () => removeSound(x), "delete"))))));
      }
      list.replaceChildren(...(out.length ? out : [empty(tr`Keine Ansage passt dazu.`)]));
    };
  };

  function removeRecording(rec) {
    const start = new Date(rec.start * 1000);
    dialog(tr`Aufnahme löschen?`, h("p", {}, tr`${member(rec.number)?.name || (rec.number ? pretty(rec.number) : rec.file)}, ${day(start)}, ${time(start)} Uhr. Das lässt sich nicht rückgängig machen.`), async () => {
      if (current?.file === rec.file) stop();
      accept(await request("/api/recordings/delete", { file: rec.file })); toast(tr`Aufnahme gelöscht`);
    }, { label: tr`Löschen`, danger: true });
  }

  // ---- Effekte: nur beim Betreten einer Seite, nie beim regelmaessigen Erneuern ----
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  let enterTimer;
  function enter(el = view) {
    clearTimeout(enterTimer); el.classList.remove("enter"); void el.offsetWidth; el.classList.add("enter");
    el.querySelectorAll(".rows > li, .flow > li").forEach((li, i) => li.style.setProperty("--i", Math.min(i, 12)));
    enterTimer = setTimeout(() => el.classList.remove("enter"), 1100);
  }
  // Der Markierungsbalken gleitet zum gewaehlten Bereich
  function moveMark() {
    const on = nav.querySelector("[aria-current]"); if (!on) return;
    Object.assign(mark.style, { transform: `translate(${on.offsetLeft}px, ${on.offsetTop}px)`, width: `${on.offsetWidth}px`, height: `${on.offsetHeight}px` });
  }
  const ORDER = Object.keys(VIEWS), depth = (path) => /^\/calls\/./.test(path) ? ORDER.indexOf("/calls/") + 0.5 : ORDER.indexOf(path);
  let shownPath = location.pathname;
  function go(back) {
    document.documentElement.dataset.direction = depth(location.pathname) < depth(shownPath) ? "back" : "forward"; shownPath = location.pathname;
    if (!document.startViewTransition || calm.matches) return show(true, back);
    const change = document.startViewTransition(() => show(true, back));
    change.ready.catch(() => {}); change.finished.catch(() => {}); // schnelles Weiterklicken bricht den Effekt ab
  }

  // ---- Navigation ohne Neuladen, damit die Wiedergabe weiterläuft ----
  const switched = h("p", { class: "switched", role: "status", hidden: true });
  const offline = h("p", { class: "offline", role: "alert", hidden: true }), view = h("div");
  const mark = h("span", { class: "mark", "aria-hidden": "true" }), nav = h("nav", { "aria-label": tr`Bereiche` }, mark, Object.entries(VIEWS).map(([path, [text, sign]]) => h("a", { href: path, title: text, "data-right": NEEDS[path] }, icon(sign), h("span", {}, text))));
  const [other, language] = window.KERBEROS_TEXTS ? ["de", "Deutsch"] : ["en", "English"];
  const source = () => h("p", { class: "source" }, h("a", { href: SOURCE, target: "_blank", rel: "noreferrer" }, tr`Quelltext (AGPL)`), h("a", { href: `/language/${other}`, lang: other }, language)); // am Handy unter dem Inhalt, sonst an der Seite
  const logout = h("button", { type: "button", class: "logout", title: tr`Abmelden`, onclick: async () => { try { await request("/api/logout", {}); location.assign("/login"); } catch (err) { toast(err.message); } } }, icon("logout"), h("span", {}, tr`Abmelden`));
  document.getElementById("app").append(h("div", { class: "shell" }, h("aside", { class: "side" }, h("div", { class: "brand" }, h("img", { src: "/static/icon.svg", alt: "" }), BRAND), nav,
    source(), logout),
  h("main", { class: "content" }, offline, switched, view, source())), player);
  function show(focus, back) {
    leave(); leave = () => {}; follow = () => {};
    const id = (location.pathname.match(/^\/calls\/([\w.-]+)$/) || [])[1], path = id ? "/calls/" : PAGES[location.pathname] && VIEWS[location.pathname] ? location.pathname : "/";
    query = back?.query || ""; filter = back?.filter || ""; line = back?.line || ""; shown = back?.shown || 50;
    nav.querySelectorAll("a").forEach((a) => a.getAttribute("href") === path ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
    document.title = `${VIEWS[path][0]} · ${BRAND}`;
    notice(); view.replaceChildren(); view.classList.remove("fit", "fill");
    update = () => {};
    if (id) callPage(view, id);
    else if (path === "/live/") livePage(view);
    else { const render = PAGES[path](view); if (render) update = () => { if (state) { redraw(render); playing(); } }; }
    update(); scrollTo(0, back?.top || 0); scrollBack(back?.areas); moveMark(); if (state) enter();
    if (focus) view.querySelector("h1")?.focus({ preventScroll: true });
  }
  document.addEventListener("click", (e) => {
    const link = e.target.closest("a[href]");
    if (!link || e.button || e.ctrlKey || e.metaKey || e.shiftKey || !(VIEWS[link.getAttribute("href")] || /^\/calls\/[\w.-]+$/.test(link.getAttribute("href")))) return;
    e.preventDefault(); if (link.pathname === location.pathname) return; keep(); history.pushState(null, "", link.href); go();
  });
  // Stand der Seite im Verlauf des Browsers merken, fuer Zurueck und Vor
  function keep() { history.replaceState({ query, filter, line, shown, top: scrollY, areas: scrollAreas() }, ""); }
  let keepTimer;
  addEventListener("scroll", () => { clearTimeout(keepTimer); const here = location.pathname; keepTimer = setTimeout(() => { if (here === location.pathname) keep(); }, 150); }, { passive: true, capture: true });
  history.scrollRestoration = "manual";
  addEventListener("popstate", (e) => { clearTimeout(keepTimer); go(e.state); });
  addEventListener("resize", () => { space(); moveMark(); });
  const kept = history.state;
  firstLoad = refresh(); firstLoad.then(() => { enter(); if (kept?.top) scrollTo(0, kept.top); scrollBack(kept?.areas); }); show(false, kept);
  setInterval(() => { if (!document.hidden) refresh(); }, 15000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
})();
