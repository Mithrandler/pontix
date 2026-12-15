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
  };

  P.nav = function (route) {
    route = String(route || "home").replace(/^#/, "");
    route = ALIAS[route] || route;
    let [name, sub = ""] = route.split("/");
    if (!screens[name]) name = "home";
    if (!sub) sub = lastSub[name] || "";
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
    const ind = P.$("rnav").querySelector(":scope > .ind"); if (ind) ind.style.opacity = name === "help" ? "0" : "1";   // pe Ajutor nu e nicio filă activă
    P.$("helpBtn").classList.toggle("on", name === "help");
    try { screens[name].mount(el, sub); } catch (e) { console.error(e); }
  };
  window.__goto = P.nav;

  P.goDay = iso => {
    P.sel = iso; P.period = { y: +iso.slice(0, 4), m: +iso.slice(5, 7) };
    P.nav(lastSub.calendar === "an" ? "calendar/luna" : "calendar");     // din An se merge pe Lună, cu ziua selectată
  };

  /* ---------- bara de sus ---------- */
  document.querySelectorAll("#rnav .rb").forEach(b => b.onclick = () => P.nav(b.dataset.r));
  P.$("helpBtn").onclick = () => P.nav("help");
  // poziționare fără animație la: redimensionare, font încărcat, fereastră afișată din tray (ResizeObserver + visibility)
  const slideTop = () => P.ui.slide(P.$("rnav"), true);
  window.addEventListener("resize", slideTop);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) slideTop(); });
  window.addEventListener("focus", slideTop);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(slideTop);
  P.ui.watch(P.$("rnav"));
  P.on("state", s => {
    P.$("who").textContent = s.employee || "";
    P.$("dry").hidden = !s.dry_run;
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
