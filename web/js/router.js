/* router.js — ecrane și navigare.
   P.router.register(name, { mount(el, sub), unmount() })
     mount   — apelat la fiecare intrare pe ecran SAU schimbare de sub-rută; `el` e containerul persistent al ecranului
               (section#v-<name>), `sub` e sub-ruta ("" = implicit / ultima folosită). Ecranul decide dacă redesenează.
     unmount — apelat când pleci de pe ecran.
   P.nav("calendar/saptamana")   window.__goto(route) = P.nav (folosit de tools/ui_shot.ps1)
   P.goDay(iso)                  → Calendar, cu ziua selectată și panoul deschis
   Rute: home | calendar/{luna,saptamana,zi,an} | stats/{prezentare,zile,grafice} | settings/{conexiune,program,concediu,prior,mementouri,aplicatie} | help/{pontez,cifre,greseli,notificari} */
(function () {
  "use strict";
  const screens = {}, lastSub = {};
  const ALIAS = { cal: "calendar", luna: "calendar", sum: "stats", rezumat: "stats", yr: "calendar/an", set: "settings", azi: "home", today: "home" };
  let current = null;

  P.router = {
    register(name, def) { screens[name] = def; },
    get current() { return current; },
    /* schimbarea limbii: fiecare ecran își golește conținutul (def.reset) și ecranul curent se redesenează în noua limbă */
    relang() {
      Object.keys(screens).forEach(n => { try { screens[n].reset && screens[n].reset(); } catch (e) { console.error(e); } });
      if (current) P.nav(current + (lastSub[current] ? "/" + lastSub[current] : ""));
    },
  };

  P.nav = function (route) {
    route = String(route || "home").replace(/^#/, "");
    route = ALIAS[route] || route;
    let [name, sub = ""] = route.split("/");
    if (!screens[name]) name = "home";
    if (!sub) sub = lastSub[name] || "";
    const subChanged = lastSub[name] !== sub;
    lastSub[name] = sub;
    const el = P.$("v-" + name);
    if (current && current !== name) {
      try { screens[current].unmount && screens[current].unmount(); } catch (e) { console.error(e); }
      P.$("v-" + current).classList.remove("on");
    }
    const entering = current !== name;
    if (entering) { const ord = ["home", "calendar", "stats", "settings", "help"]; el.style.setProperty("--dir", ord.indexOf(name) >= ord.indexOf(current) ? 1 : -1); }
    current = name;
    document.body.dataset.route = name;
    if (entering) el.classList.add("on");
    document.querySelectorAll("#rnav .rb").forEach(b => b.classList.toggle("on", b.dataset.r === name));
    P.ui.slide(P.$("rnav"));
    const ind = P.$("rnav").querySelector(":scope > .ind"); if (ind) ind.style.opacity = name === "help" || name === "settings" ? "0" : "1";   // pe Ajutor / Setări nu e nicio filă activă în meniu
    P.$("helpBtn").classList.toggle("on", name === "help");
    P.$("setBtn").classList.toggle("on", name === "settings");
    // al treilea argument: "enter" = ecranul tocmai se deschide, "sub" = doar altă sub-rută, "" = nimic nou → ecranul decide ce animă (P.enter)
    try { screens[name].mount(el, sub, entering ? "enter" : subChanged ? "sub" : ""); } catch (e) { console.error(e); }
  };
  window.__goto = P.nav;

  P.goDay = iso => {
    P.sel = iso; P.period = { y: +iso.slice(0, 4), m: +iso.slice(5, 7) };
    P.nav(lastSub.calendar === "an" ? "calendar/luna" : "calendar");     // din An se merge pe Lună, cu ziua selectată
  };

  /* ---------- limba: comutator RO | EN ---------- */
  const paintLang = () => document.querySelectorAll("#langSw button").forEach(b => b.classList.toggle("on", b.dataset.lang === P.lang));
  P.onLang(() => {
    paintLang(); whoKey = null; if (P.live) paintWho(P.live.employee);
    P.ui.slide(P.$("rnav"), true);
    P.router.relang();
  });
  document.querySelectorAll("#langSw button").forEach(b => b.onclick = async () => {
    const code = b.dataset.lang; if (code === P.lang || P.langPending) return;
    P.langPending = true;
    try {
      const r = await P.api().set_lang(code);
      if (r && r.ok) { if (r.state) P.live = r.state; P.setLang(code); } else P.toast((r && r.error) || P.t("app.toast.langFail"), 5000);
    } catch (e) { P.toast(P.t("app.toast.langFail"), 5000); }
    finally { P.langPending = false; }
  });
  P.i18nApply(document); paintLang();

  /* ---------- bara de sus ---------- */
  document.querySelectorAll("#rnav .rb").forEach(b => b.onclick = () => P.nav(b.dataset.r));
  P.$("helpBtn").onclick = () => P.nav("help");
  P.$("setBtn").onclick = () => P.nav("settings");
  /* versiune nouă pregătită: bulină pe roata dințată și pe „Aplicație” din meniul Setărilor, tot timpul cât e disponibilă
     (update_status nu folosește rețeaua: doar citește ce a descărcat deja verificarea zilnică) */
  P.updBadge = u => {
    const v = u && u.state === "pregatit" && u.staged ? u.staged : "";
    document.documentElement.classList.toggle("upd-avail", !!v);
    const b = P.$("setBtn"), t = v ? P.t("set.updateNow", { v }) : P.t("nav.settings");
    if (b.title !== t) { b.title = t; b.setAttribute("aria-label", t); }
  };
  const updPoll = async () => { try { P.updBadge(await P.api().update_status()); } catch (e) { /* fără API (încă) */ } };
  window.addEventListener("pywebviewready", () => { setTimeout(updPoll, 1500); setInterval(updPoll, 5 * 60 * 1000); });
  // poziționare fără animație la: redimensionare, font încărcat, fereastră afișată din tray (ResizeObserver + visibility)
  const slideTop = () => P.ui.slide(P.$("rnav"), true);
  window.addEventListener("resize", slideTop);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) slideTop(); });
  window.addEventListener("focus", slideTop);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(slideTop);
  P.ui.watch(P.$("rnav"));
  // numele pe două rânduri: primul cuvânt (numele de familie) deasupra, restul (prenumele) dedesubt; un singur cuvânt = un rând
  var whoKey = null;
  const paintWho = name => {
    if (name === whoKey) return;
    whoKey = name;
    const t = String(name || "").trim().split(/\s+/).filter(Boolean), esc = P.fmt.esc;
    P.$("who").innerHTML = t.length > 1 ? `<span>${esc(t[0])}</span><span>${esc(t.slice(1).join(" "))}</span>` : esc(t[0] || "");
  };
  P.on("state", s => {
    paintWho(s.employee);
    P.$("dry").hidden = !s.dry_run;
    document.documentElement.classList.toggle("no-frames", s.frames === false);   // Setări › Aplicație › Chenare
  });

  /* ---------- pornire ---------- */
  window.addEventListener("pywebviewready", async () => {
    await P.poll();
    P.nav(current || "home");
    try {
      const st = await P.api().settings();
      if (!st.setup_done && P.showSetup) P.showSetup();
      else if (P.live && !P.live.configured) P.nav("settings");
    } catch (e) { console.error(e); }
    P.startLoops();
  });
})();
