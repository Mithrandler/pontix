/* api.js — puntea către Python (pywebview) + starea comună între ecrane.
   P.api()      → window.pywebview.api (toate metodele întorc dict-uri JSON, vezi controller.py / app.py Api)
   P.live       → ultima stare de la api.state() (actualizată la 1 s, emite "state")
   P.period     → { y, m } luna/anul afișat în Calendar și Statistici (comun, ca să nu se piardă la schimbarea ecranului)
   P.sel        → ziua selectată (ISO) sau null
   P.month(y,m) → api.month cu cache scurt; P.changed() golește cache-ul și emite "data" */
(function () {
  "use strict";
  P.api = () => window.pywebview.api;
  P.live = null;
  P.busy = false;
  const now = new Date();
  P.period = { y: now.getFullYear(), m: now.getMonth() + 1 };
  P.sel = null;

  const cache = new Map();
  P.month = async (y, m, fresh) => {
    const k = `${y}-${m}`;
    if (!fresh && cache.has(k)) return cache.get(k);
    const r = await P.api().month(y, m); cache.set(k, r); return r;
  };
  P.changed = () => { cache.clear(); P.emit("data"); };

  /* „Ai de recuperat X” pe mijlocul barei unui ecran (Calendar, Statistici): totalul până ieri, ca pe ecranul Azi.
     Variante: lungă (≥ 940px), scurtă „De recuperat −6:00”, doar cifra (< 860px). CSS: .tb-bal în layout.css */
  P.paintBal = box => {
    if (!box || !P.live || typeof P.live.total_prev_min !== "number") return;
    const m = typeof P.live.total_live_min === "number" ? P.live.total_live_min : P.live.total_prev_min, b = P.roBal(m);
    const short = m ? `<span class="sl">${P.t(m < 0 ? "bar.toMake" : "bar.extra")} </span><b class="num ${b.cls}">${P.fmt.fdiff(m * 60)}</b>` : P.t("bar.even");
    const html = `<span class="l">${b.lbl}${m ? ` <b class="num ${b.cls}">${b.val}</b>` : ""}</span><span class="s">${short}</span>`;
    if (box.innerHTML !== html) box.innerHTML = html;
    // titlu (tooltip) doar când textul întreg nu încape și se vede varianta scurtă; altfel ar repeta ce e deja scris
    if (m && innerWidth < 940) box.title = `${b.lbl} ${b.val}`; else box.removeAttribute("title");
  };

  P.poll = async () => {
    try {
      const s = await P.api().state(); P.live = s;
      if (s.lang && s.lang !== P.lang && !P.langPending) P.setLang(s.lang);      // limba din config (alt fereastră / prima pornire)
      P.emit("state", s);
    } catch (e) { /* puntea nu e gata */ }
  };
  P.startLoops = () => {
    setInterval(P.poll, 1000);
    setInterval(() => { if (!P.busy) { cache.clear(); P.emit("refresh"); } }, 30000);
  };
})();
