/* util.js — namespace-ul global P: constante, formatări, text în română, toast, tooltip, componente de submeniu.
   Fără DOM la încărcare (în afară de ascultătorul de tooltip), ca să poată fi testat în node (tests/test_web_util.mjs). */
var P = window.P = window.P || {};
(function () {
  "use strict";
  P.$ = id => document.getElementById(id);

  /* ---------- constante ---------- */
  /* P.KIND, P.RO_WD, P.RO_WDL, P.RO_MON, P.RO_MON3 sunt getter-e în i18n.js (urmează limba curentă) */
  P.ICON = name => `<svg class="ic"><use href="#i-${name}"/></svg>`;   // simboluri din index.html: lock, unlock, doc, down

  /* ---------- formatări ---------- */
  const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const fh = s => { const sg = s <= -60 ? "−" : ""; s = Math.floor(Math.abs(s) / 60); return `${sg}${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
  const wdOf = iso => (new Date(iso + "T12:00:00").getDay() + 6) % 7;
  P.fmt = {
    esc,
    fh,                                                    // secunde → „h:mm" (minus tipografic)
    fhs: s => { const sg = s <= -1 ? "−" : ""; s = Math.floor(Math.abs(s)); return `${sg}${Math.floor(s / 3600)}:${String(Math.floor(s % 3600 / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`; },   // valoarea EXACTĂ, cu secunde (pentru hover)
    fdiffs: s => (s >= 1 ? "+" : "") + P.fmt.fhs(s),                                   // exact, cu semn
    fdiff: s => (s >= 60 ? "+" : "") + fh(s),               // secunde → „+h:mm" / „−h:mm"
    hhmm: s => `${String(Math.floor(s / 3600)).padStart(2, "0")}:${String(Math.floor(s % 3600 / 60)).padStart(2, "0")}`,  // secunde de la miezul nopții
    fnum: n => { n = Number(n) || 0; return Number.isInteger(n) ? String(n) : n.toFixed(1).replace(".", ","); },
    wdOf,                                                  // 0 = luni
    dlong: iso => `${P.RO_WDL[wdOf(iso)]}, ${+iso.slice(8)} ${P.RO_MON[+iso.slice(5, 7) - 1]}`,   // „joi, 26 noiembrie" / „Thursday, 26 November"
    dshort: iso => `${P.RO_WD[wdOf(iso)]} ${iso.slice(8)}.${iso.slice(5, 7)}`,
    dlabel: iso => `${P.RO_WD[wdOf(iso)]} ${iso.slice(8)}`,
    monthTitle: (y, m) => `${P.RO_MON[m - 1]} ${y}`,
    iso: d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`,
    cls: neg => neg ? "neg" : "pos",
    hmToMin: s => { const p = String(s || "").trim().split(":").map(Number); if (!p.length || p.some(isNaN)) return NaN; return (p[0] || 0) * 60 + (p[1] || 0) + (p[2] || 0) / 60; },
    minToHm: m => `${Math.floor(Math.abs(m) / 60)}:${String(Math.floor(Math.abs(m) % 60)).padStart(2, "0")}`,
  };
  P.tipAttr = t => `data-tip="${esc(t)}"`;
  /* intrare în cascadă, aceeași pe toate ecranele: P.enter([blocuri…]) animă (keyframes `pop` din base.css) fiecare bloc vizibil,
     la 40 ms unul după altul. Stil inline, scos la final: elementele redesenate la reîmprospătare nu mai primesc animația,
     iar className-ul rescris (ex. ceasul din Azi) nu o întrerupe. prefers-reduced-motion: `* { animation: none !important }` din base.css. */
  const ENTER_MS = 420, ENTER_STEP = 45;
  // direcția după locul blocului (decis: sus = de sus, coloana dreaptă = din lateral, meniuri laterale = din stânga); restul `pop` (de jos, discret)
  const ENTER_DIR = [
    [".toolbar, .st-head, .hlp-h, .sethead, .clock, .sclock", "enterDown"],
    [".side", "enterLeft"],
    [".tright .row, .tright .tfoot, .tright, .setpane > *, .hq", "enterRight"],
  ];
  const enterAnim = e => (ENTER_DIR.find(([sel]) => e.matches(sel)) || [0, "pop"])[1];
  P.enter = items => {
    let i = 0;
    [...items].forEach(e => {
      if (!e || e.hidden || !e.getClientRects().length) return;
      clearTimeout(e._enterT);
      e.style.animation = "none"; void e.offsetWidth;
      e.style.animation = `${enterAnim(e)} ${ENTER_MS}ms var(--ease) both`; e.style.animationDelay = (i * ENTER_STEP) + "ms";
      e._enterT = setTimeout(() => { e.style.animation = ""; e.style.animationDelay = ""; }, i * ENTER_STEP + ENTER_MS + 80);
      i++;
    });
  };
  /* iconiță ⓘ cu explicația în tooltip (în locul textelor lungi de sub titluri) */
  P.infoIcon = t => `<i class="info" data-tip="${esc(t)}">i</i>`;

  /* ---------- durate scrise cu cuvinte (regulă decisă: „Ai de recuperat 6 ore și 33 de minute") ---------- */
  // română: „1 oră”, „5 ore”, „20 de ore”; engleză: „1 hour”, „5 hours”
  const roUnit = (n, one, many) => P.lang === "en" ? `${n} ${n === 1 ? one : many}`
    : n === 1 ? `1 ${one}` : (n === 0 || (n % 100 >= 1 && n % 100 <= 19) ? `${n} ${many}` : `${n} de ${many}`);
  P.roDur = totalMin => {
    const a = Math.abs(Math.round(totalMin)), h = Math.floor(a / 60), m = a % 60;
    const H = roUnit(h, P.t("u.h1"), P.t("u.hN")), M = roUnit(m, P.t("u.m1"), P.t("u.mN"));
    return h && m ? `${H} ${P.t("u.and")} ${M}` : h ? H : m ? M : P.t("dur.zero");
  };
  P.roBal = min => min < 0 ? { lbl: P.t("bal.neg"), val: P.roDur(min), cls: "neg" }
    : min > 0 ? { lbl: P.t("bal.pos"), val: P.roDur(min), cls: "pos" } : { lbl: P.t("bal.zero"), val: P.t("bal.zeroVal"), cls: "" };
  /* scurt, pentru rândul mic „recuperat azi +9 min” / „+1 oră și 20 min” */
  P.roDurShort = totalMin => {
    const a = Math.abs(Math.round(totalMin)), h = Math.floor(a / 60), m = a % 60;
    const H = h === 1 ? P.t("dur.s.h1") : P.t("dur.s.hN", { h });
    return h ? (m ? P.t("dur.s.hm", { H, m }) : H) : P.t("dur.s.m", { m });
  };
  /* rândul mic de sub total, cu cifra verde: „recuperat azi +9 min” (sau „în plus azi” când totalul e pe plus) */
  P.overTodayHtml = (overMin, prevMin) => overMin > 0
    ? `${P.t(prevMin < 0 ? "over.rec" : "over.extra")} <b class="pos">+${P.roDurShort(overMin)}</b>` : "";
  /* treapta de oră FIXĂ a totalului (minute): −5:01 → −6, −5:00 → −5, +0:59 → 0, +1:00 → 1; crește doar la o oră fixă atinsă */
  P.hourStep = t => t < 0 ? -Math.ceil(-t / 60) : Math.floor(t / 60);
  /* la fiecare oră fixă atinsă: o pastilă „+1 oră” plutește lângă total și se stinge (.hour-chip din base.css); se șterge singură */
  P.pulse = (el, hours) => {
    if (!el || !el.parentElement) return;
    const n = Math.max(1, hours || 1), box = el.parentElement;
    if (getComputedStyle(box).position === "static") box.style.position = "relative";
    const c = document.createElement("span");
    c.className = "hour-chip"; c.textContent = n === 1 ? P.t("pulse.1") : P.t("pulse.n", { n });
    box.appendChild(c);
    c.addEventListener("animationend", () => c.remove(), { once: true });
  };
  P.roBalShort = min => min < 0 ? P.t("bal.short.neg", { d: P.roDur(min) }) : min > 0 ? P.t("bal.short.pos", { d: P.roDur(min) }) : P.t("bal.short.zero");

  /* ---------- magistrală de evenimente ----------
     "state"   (s)     — la fiecare secundă, starea live (api.state)
     "data"    ()      — după orice modificare de date (pontare, eveniment, tip zi, notă, prior, setări, închidere lună)
     "refresh" ()      — la 30 s, reîncărcare discretă a ecranului vizibil */
  const subs = {};
  P.on = (ev, fn) => { (subs[ev] = subs[ev] || []).push(fn); };
  P.emit = (ev, ...a) => (subs[ev] || []).forEach(fn => { try { fn(...a); } catch (e) { console.error(e); } });

  /* ---------- toast ---------- */
  P.toast = (text, ms = 4200) => {
    const t = P.$("toast"); if (!t) return; t.textContent = text; t.classList.add("on");
    clearTimeout(P.toast.h); P.toast.h = setTimeout(() => t.classList.remove("on"), ms);
  };

  /* ---------- componente de submeniu (aceeași semnătură pentru toate) ----------
     items = [{ id, label }], active = id, onChange(id). Întorc { el, set(id) }.
     seg  = comutator segmentat (Lună | Săptămână | Zi)
     tabs = sub-file cu linie care alunecă (Prezentare · Zile · Grafice · An)
     side = listă laterală (secțiunile din Setări) */
  function menu(kind, items, active, onChange) {
    const el = document.createElement(kind === "side" ? "nav" : "div");
    el.className = kind;
    el.innerHTML = (kind === "tabs" ? `<i class="ind"></i>` : "") +
      items.map(it => `<button type="button" data-id="${esc(it.id)}">${kind === "side" && it.icon ? P.ICON(it.icon) : ""}${esc(it.label)}</button>`).join("");
    const set = id => {
      el.querySelectorAll("button").forEach(b => b.classList.toggle("on", b.dataset.id === id));
      if (kind === "tabs") requestAnimationFrame(() => P.ui.slide(el));
    };
    el.querySelectorAll("button").forEach(b => b.onclick = () => { if (!b.classList.contains("on")) { set(b.dataset.id); onChange && onChange(b.dataset.id); } });
    set(active);
    if (kind === "tabs") P.ui.watch(el);
    return { el, set };
  }
  P.ui = {
    seg: (items, active, onChange) => menu("seg", items, active, onChange),
    tabs: (items, active, onChange) => menu("tabs", items, active, onChange),
    side: (items, active, onChange) => menu("side", items, active, onChange),
    /* Indicatorul .ind sub butonul .on — „linie elastică”: capătul din față pleacă primul, cel din spate îl ajunge
       din urmă (linia se întinde peste ambele file, apoi se strânge). instant=true: fără animație (prima poziționare,
       redimensionare, fereastra abia afișată din tray — altfel apărea o linie greșită câteva secunde). */
    slide(box, instant) {
      const b = box.querySelector("button.on"), i = box.querySelector(":scope > .ind"); if (!b || !i) return;
      const W = box.clientWidth;
      if (!W || !b.offsetWidth) { box._placed = false; i.style.opacity = "0"; return; }   // încă ascuns: nu desena greșit
      const pad = box.classList.contains("rnav") ? 14 : 10;
      const L = b.offsetLeft + pad, R = W - (b.offsetLeft + b.offsetWidth - pad);
      const still = instant || !box._placed || (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches);
      if (still) {
        i.style.transition = "none"; i.style.left = L + "px"; i.style.right = R + "px";
        void i.offsetWidth; i.style.transition = ""; i.style.opacity = "1";
      } else if (L !== box._L) {
        const e = "cubic-bezier(.22,.8,.24,1)", lead = ".26s", tail = ".42s";
        i.style.transition = L > box._L ? `right ${lead} ${e}, left ${tail} ${e} .06s` : `left ${lead} ${e}, right ${tail} ${e} .06s`;
        i.style.left = L + "px"; i.style.right = R + "px";
      }
      box._placed = true; box._L = L;
    },
    /* repoziționează fără animație când containerul își schimbă mărimea (inclusiv când fereastra devine vizibilă) */
    watch(box) {
      if (box._watched || typeof ResizeObserver === "undefined") return;
      box._watched = true;
      new ResizeObserver(() => P.ui.slide(box, true)).observe(box);
    },
    /* bară de perioadă: ◂ titlu ▸ [Azi]; întoarce { el, setTitle(text, locked) } */
    period(onShift, onToday) {
      const el = document.createElement("div"); el.className = "nav";
      el.innerHTML = `<button class="icon-btn" data-s="-1" title="${esc(P.t("ui.prev"))}">‹</button>` +
        `<div class="title"><span></span><span class="lk" title="${esc(P.t("ui.locked"))}">${P.ICON("lock")}</span></div>` +
        `<button class="icon-btn" data-s="1" title="${esc(P.t("ui.next"))}">›</button>` + (onToday ? `<button class="pill-btn" data-t>${esc(P.t("ui.today"))}</button>` : "");
      el.querySelectorAll("[data-s]").forEach(b => b.onclick = () => onShift(+b.dataset.s));
      if (onToday) el.querySelector("[data-t]").onclick = onToday;
      return { el, setTitle(t, locked) { el.querySelector(".title span").textContent = t; el.querySelector(".lk").classList.toggle("on", !!locked); } };
    },
  };

  /* ---------- tooltip pentru orice [data-tip] ---------- */
  if (typeof document !== "undefined" && document.addEventListener) {
    document.addEventListener("mousemove", e => {
      const el = e.target.closest && e.target.closest("[data-tip]"), t = P.$("tip"); if (!t) return;
      if (!el) { t.classList.remove("on"); return; }
      t.textContent = el.dataset.tip; t.classList.add("on");
      t.style.left = Math.min(e.clientX + 14, innerWidth - t.offsetWidth - 8) + "px";
      t.style.top = Math.min(e.clientY + 16, innerHeight - t.offsetHeight - 8) + "px";
    });
  }
})();
