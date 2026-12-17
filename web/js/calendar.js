/* calendar.js — ecranul „Calendar": Lună | Săptămână | Zi + panoul zilei.
   Rute: calendar/luna (implicit) · calendar/saptamana · calendar/zi.
   Totalurile vin din controller (month/day); aici doar se desenează. */
(function () {
  "use strict";
  const { esc, cls, dlong, dshort, dlabel, fh, fhs, fdiff, fdiffs, hhmm, iso: isoOf, wdOf } = P.fmt;
  const tip = P.tipAttr;
  const VIEWS = ["luna", "saptamana", "zi", "an"];
  const REASONS_RO = ["Deces soț/soție, copil, părinte, socri", "Deces frate, soră, bunic", "Căsătoria angajatului", "Căsătoria unui copil", "Nașterea unui copil (tată)"];
  const REASON_DAYS = [3, 1, 5, 2, 5];
  const reasonLabel = v => { const i = REASONS_RO.indexOf(v); return i >= 0 ? P.t("reason." + i) : v; };
  let el = null, built = false, mounted = false, per = null, seg = null;
  let view = "luna", anchor = isoOf(new Date());          // ziua de referință a vederii (ISO)
  let sets = [], anchorDs = null, seq = 0;               // lunile încărcate pentru vederea curentă

  const q = k => el.querySelector(`[data-r="${k}"]`);
  const pad = n => String(n).padStart(2, "0");
  const D = s => new Date(s + "T12:00:00");
  const addDays = (s, n) => { const d = D(s); d.setDate(d.getDate() + n); return isoOf(d); };
  const mondayOf = s => addDays(s, -wdOf(s));
  const todayIso = () => isoOf(new Date());
  const monthKey = s => s.slice(0, 7);
  const findDay = s => { for (const x of sets) { const d = x.ds.days.find(c => c.iso === s); if (d) return { d, ds: x.ds }; } return null; };
  const weekIsos = () => { const m = mondayOf(anchor); return [0, 1, 2, 3, 4, 5, 6].map(i => addDays(m, i)); };
  const rangeHas = s => view === "luna" ? monthKey(s) === monthKey(anchor) : view === "saptamana" ? weekIsos().includes(s) : s === anchor;

  /* ---------- schelet ---------- */
  function build(root) {
    el = root;
    root.innerHTML = `<div class="toolbar"><div data-r="seg"></div><div class="tb-bal" data-r="bal"></div><div data-r="per"></div></div>
      <div class="panel cal-wrap" data-r="wrap" data-wide-ok>
        <div class="cal-main" data-r="main"></div>
        <aside class="detail" data-r="detail"><div class="in" data-r="detailIn"></div></aside>
      </div>`;
    seg = P.ui.seg(VIEWS.map(id => ({ id, label: P.t("cal." + id) })), view, id => P.nav("calendar/" + id));
    // fiecare buton are eticheta întreagă și una scurtă (Săpt.); bara alege singură varianta care încape (fitBar)
    seg.el.querySelectorAll("button").forEach(b => { b.innerHTML = `<span class="lf">${esc(P.t("cal." + b.dataset.id))}</span><span class="ls">${esc(P.t("cal." + b.dataset.id + ".s"))}</span>`; });
    q("seg").replaceWith(seg.el);
    window.addEventListener("resize", () => requestAnimationFrame(fitBar));
    per = P.ui.period(shift, goToday);
    q("per").replaceWith(per.el);
    built = true;
  }

  function setAnchor(s) { anchor = s; P.period = { y: +s.slice(0, 4), m: +s.slice(5, 7) }; }
  function shift(n) {
    if (view === "an") { setAnchor(`${P.period.y + n}-${pad(P.period.m)}-01`); P.sel = null; }
    else if (view === "luna") { const d = new Date(P.period.y, P.period.m - 1 + n, 1); setAnchor(isoOf(d)); P.sel = null; }
    else if (view === "saptamana") { setAnchor(addDays(anchor, 7 * n)); P.sel = null; }
    else { setAnchor(addDays(anchor, n)); P.sel = anchor; }
    load(true);
  }
  function goToday() { setAnchor(todayIso()); P.sel = view === "zi" ? anchor : null; load(true); }

  /* ---------- titluri ---------- */
  function title() {
    if (view === "an") return String(P.period.y);
    if (view === "luna") return P.fmt.monthTitle(P.period.y, P.period.m);
    if (view === "zi") { const y = +anchor.slice(0, 4); return dlong(anchor) + (y === new Date().getFullYear() ? "" : " " + y); }
    const a = D(weekIsos()[0]), b = D(weekIsos()[6]), M = P.RO_MON;
    if (a.getFullYear() !== b.getFullYear()) return `${a.getDate()} ${M[a.getMonth()]} ${a.getFullYear()} – ${b.getDate()} ${M[b.getMonth()]} ${b.getFullYear()}`;
    if (a.getMonth() !== b.getMonth()) return `${a.getDate()} ${M[a.getMonth()]} – ${b.getDate()} ${M[b.getMonth()]} ${b.getFullYear()}`;
    return `${a.getDate()}–${b.getDate()} ${M[a.getMonth()]} ${a.getFullYear()}`;
  }

  /* ---------- încărcare ---------- */
  async function load(animate) {
    const my = ++seq;
    if (view === "an") {                                    // An: 12 mini-calendare, fără panoul zilei
      q("wrap").className = "panel cal-wrap is-year"; closeDay();
      per.setTitle(title(), false); fitBar();
      try { const Y = await P.api().year(P.period.y); if (my !== seq || !mounted) return; renderYear(Y, q("main")); }
      catch (e) { q("main").innerHTML = `<div class="empty">${P.t("cal.yearFail")}</div>`; }
      return;
    }
    const keys = view === "saptamana" ? [...new Set([weekIsos()[0], weekIsos()[6]].map(monthKey))] : [monthKey(anchor)];
    const got = await Promise.all(keys.map(k => P.month(+k.slice(0, 4), +k.slice(5, 7)).then(ds => ({ key: k, ds }))));
    if (my !== seq || !mounted) return;
    sets = got;
    anchorDs = (got.find(x => x.key === monthKey(anchor)) || got[0]).ds;
    per.setTitle(title(), anchorDs.locked);
    paintBal();
    q("wrap").className = "panel cal-wrap" + (view === "zi" ? " is-day" : "");
    if (view === "luna") renderMonth(animate);
    else if (view === "saptamana") renderWeek(animate);
    if (view === "zi") { P.sel = anchor; await showDay(anchor, animate); }
    else if (P.sel && rangeHas(P.sel)) await showDay(P.sel); else closeDay();
  }

  /* totalul de recuperat (ca pe ecranul Azi: până ieri, zilele încheiate) — pe mijlocul barei */
  function paintBal() { if (built) { P.paintBal(q("bal")); fitBar(); } }
  /* bara încape întotdeauna: dacă totalul nu încape întreg, se scurtează pe rând butoanele de vedere (Săpt.),
     apoi totalul („De recuperat −5:40”), apoi doar cifra („−5:40”) */
  function fitBar() {
    if (!built || !mounted) return;
    const bal = q("bal"), tb = el.querySelector(".toolbar"), steps = ["seg-s", "bal-s", "bal-t"];
    tb.classList.remove(...steps);
    if (!bal.clientWidth) return;
    for (const c of steps) { if (bal.scrollWidth <= bal.clientWidth + 0.5) break; tb.classList.add(c); }
  }
  P.on("state", () => { if (mounted) paintBal(); });

  /* ---------- lună ---------- */
  function renderMonth(animate) {
    const data = anchorDs;
    q("main").innerHTML = `<div class="wk">${P.t("wd.head").map(w => `<div>${w}</div>`).join("")}</div><div class="grid" data-r="grid"></div>`;
    const g = q("grid");
    for (let i = 0; i < data.days[0].wd; i++) g.insertAdjacentHTML("beforeend", `<div class="cell blank"></div>`);
    data.days.forEach((d, i) => {
      const b = document.createElement("button");
      b.className = ["cell", d.kind === "weekend" ? "weekend" : "", d.kind === "prior" ? "prior" : "", d.future ? "future" : "", d.today ? "istoday" : "",
                     d.iso === P.sel ? "sel" : ""].join(" ");
      b.style.setProperty("--i", animate ? i : 0); if (!animate) b.style.animation = "none";
      const mk = (c, full, short) => `<span class="tag ${c}${c === "holiday" || c === "legal" || c === "concediu" || c === "liber" ? " lg" : ""}"><span class="full">${full}</span><span class="short">${short}</span></span>`;
      let tag = "";
      if (d.missing) tag = mk("missing", P.t("cal.missing"), P.t("cal.missing.s"));
      else if (d.kind === "weekend") tag = d.has ? mk("weekend", P.t("cal.weekend"), P.t("cal.weekend.s")) : "";
      else if (d.kind === "holiday") tag = mk("holiday", d.holiday_name || P.t("cal.holiday"), P.t("cal.holiday.s"));
      else if (d.kind === "concediu") tag = mk("concediu", P.t("cal.concediu"), P.t("cal.concediu.s"));
      else if (d.kind === "liber") tag = mk("liber", P.t("cal.liber"), P.t("cal.liber.s"));
      else if (d.kind === "legal") tag = mk("legal", P.t("cal.legal"), P.t("cal.legal.s"));
      else if (d.kind === "prior") b.title = P.t("cal.prior");
      // zi liberă (concediu / familie / sărbătoare) fără lucru: doar eticheta, fără „0:00 +0:00” (nu încăpeau lângă ea)
      const offIdle = ["holiday", "concediu", "liber", "legal"].includes(d.kind) && !(d.worked_s > 0);
      const show = !offIdle && (d.diff && d.kind !== "weekend" || (d.diff && d.has));
      // heatmap după diferență (60 min ≈ intensitatea maximă) + punct auriu la overtime; tooltip cu detaliile zilei
      const mn = show && typeof d.diff_s === "number" ? d.diff_s / 60 : 0, over = mn >= 1;
      if (Math.abs(mn) >= 1) { b.classList.add(mn > 0 ? "hot-pos" : "hot-neg"); b.style.setProperty("--heat", Math.min(17, 4 + Math.abs(mn) / 60 * 10).toFixed(1) + "%"); }
      const tip = dayTip(d, over);
      if (tip) b.dataset.tip = tip;
      const nt = (d.note || "").trim();        // ✎ = ziua are notă; textul întreg în tooltip
      b.innerHTML = `<span class="d">${d.d}</span>${tag}<span class="w num">${offIdle ? "" : d.worked || (d.missing ? "0:00" : "")}</span>` + (nt ? `<span class="nt" ${P.tipAttr(nt)}>✎</span>` : "") +
        (d.server_reset ? `<span class="sr" ${P.tipAttr(P.t("cal.srvReset"))}>⟲</span>` : "") +
        `<span class="df num ${cls(d.neg)}">${show ? d.diff : ""}</span>` + (show && !d.zero ? `<i class="bd ${cls(d.neg)}"></i>` : "");
      b.onclick = () => select(d.iso, b, ".cell.sel");
      g.appendChild(b);
    });
  }
  /* tooltip la hover pe o zi: doar lucrat exact + diferență (fără să deschizi ziua) */
  function dayTip(d, over) {
    // doar unde aduce ceva nou: valoarea exactă (cu secunde) a zilelor lucrate; zilele cu etichetă (sărbătoare/concediu/liber/lipsă) nu repetă textul din celulă
    if (d.kind === "prior" || !d.has || typeof d.worked_s !== "number") return "";
    return typeof d.diff_s === "number" && d.diff ? `${P.fmt.fhs(d.worked_s)} · ${P.fmt.fdiffs(d.diff_s)}` : P.fmt.fhs(d.worked_s);
  }  function select(s, node, selSel) {
    P.sel = s; el.querySelectorAll(selSel).forEach(c => c.classList.remove("sel")); node.classList.add("sel"); showDay(s);
  }

  /* ---------- axă orară (comună Săptămână / Zi) ---------- */
  const fdur = s => s < 60 ? `${Math.round(s)} s` : s < 3600 ? `${Math.floor(s / 60)} min` : `${Math.floor(s / 3600)} h ${pad(Math.floor(s % 3600 / 60))} min`;
  const segName = x => x.k === "WORK" ? P.t("seg.work") : x.over ? P.t("seg.over") : P.t("seg.rest");
  const segCls = x => x.k === "WORK" ? "w" : x.over ? "o" : "r";
  function axisRange(dayList) {
    let lo = 7, hi = 19;
    dayList.forEach(d => (d.segments || []).forEach(x => { lo = Math.min(lo, Math.floor(x.s / 3600)); hi = Math.max(hi, Math.ceil(x.e / 3600)); }));
    return { lo: Math.max(0, lo), hi: Math.min(24, Math.max(hi, lo + 1)) };
  }
  const blocks = (segs, r) => (segs || []).map(x => {
    const span = r.hi - r.lo, l = Math.max(0, (x.s / 3600 - r.lo) / span * 100), w = Math.min(100 - l, (x.e - x.s) / 3600 / span * 100);
    return `<i class="cal-b ${segCls(x)}" style="left:${l.toFixed(3)}%;width:max(${w.toFixed(3)}%,2px)" ${P.tipAttr(`${hhmm(x.s)}–${hhmm(x.e)} · ${fdur(x.e - x.s)}`)}></i>`;
  }).join("");
  const axisHead = r => { let h = ""; for (let t = r.lo; t <= r.hi; t++) h += `<span style="left:${((t - r.lo) / (r.hi - r.lo) * 100).toFixed(3)}%">${pad(t)}</span>`; return h; };
  const legend = () => `<div class="cal-leg"><span><i class="cal-b w"></i>${P.t("seg.work")}</span><span><i class="cal-b r"></i>${P.t("seg.rest")}</span><span><i class="cal-b o"></i>${P.t("seg.over")}</span></div>`;
  const noteFor = d => d.kind === "prior" ? P.t("cal.prior") : d.missing ? P.t("cal.missing") : d.kind === "holiday" ? `${P.t("cal.holidayLong")}${d.holiday_name ? " · " + d.holiday_name : ""}` : d.kind === "concediu" ? P.t("cal.concediu")
    : d.kind === "liber" ? P.t("cal.liber") : d.kind === "legal" ? P.t("cal.legal") : d.kind === "weekend" ? P.t("cal.weekend") : "";
  const noteCls = d => d.missing ? "missing" : d.kind === "holiday" ? "holiday" : d.kind === "concediu" ? "concediu" : d.kind === "liber" ? "liber" : d.kind === "legal" ? "legal" : "mut";

  /* ---------- săptămână ---------- */
  function renderWeek(animate) {
    const days = weekIsos().map(s => { const f = findDay(s); return f ? f.d : { iso: s, d: +s.slice(8), wd: wdOf(s), kind: "none", segments: [] }; });
    const r = axisRange(days);
    const rows = days.map((d, i) => {
      const segs = d.segments || [];
      const note = segs.length ? "" : noteFor(d);
      const diff = d.diff && (d.kind !== "weekend" || d.has) ? `<span class="cal-df num ${cls(d.neg)}">${d.diff}</span>` : "";
      return `<button class="cal-row ${d.kind === "weekend" ? "weekend" : ""} ${d.kind === "prior" ? "prior" : ""} ${d.future ? "future" : ""} ${d.today ? "istoday" : ""} ${d.iso === P.sel ? "sel" : ""}" data-iso="${d.iso}" ${(t => t ? P.tipAttr(t) : "")(dayTip(d, d.diff_s >= 60))} style="--i:${animate ? i : 0}${animate ? "" : ";animation:none"}">` +
        `<span class="cal-day"><span class="cal-dn num">${+d.iso.slice(8)}</span><span class="cal-dw">${P.RO_WD[wdOf(d.iso)]}</span></span>` +
        `<span class="cal-track" style="--n:${r.hi - r.lo}">${blocks(segs, r)}${note ? `<span class="cal-note ${noteCls(d)}">${note}</span>` : ""}</span>` +
        `<span class="cal-tot"><span class="cal-w num">${d.worked || "–"}</span>${diff}</span></button>`;
    }).join("");
    q("main").innerHTML = `<div class="cal-axis"><span></span><span class="cal-ticks">${axisHead(r)}</span><span></span></div><div class="cal-rows">${rows}</div>${legend()}`;
    q("main").querySelectorAll(".cal-row").forEach(b => b.onclick = () => select(b.dataset.iso, b, ".cal-row.sel"));
  }

  /* ---------- zi ---------- */
  function renderDayMain(d, iso) {
    const c = d.cell, segs = c.segments || [], r = axisRange([c]);
    const LI = { worked: "check", target: "flag", rest: "cup", diff: "refresh" };
    const stat = (l, v, k, ex) => `<div><small>${P.ICON(LI[l])}${P.t("cal.stat." + l)}</small><b class="num ${k || ""}" ${typeof ex === "number" ? P.tipAttr(l === "diff" ? P.fmt.fdiffs(ex) : P.fmt.fhs(ex)) : ""}>${v}</b></div>`;
    const empty = !segs.length ? noteFor(c) || P.t("cal.noEvents") : "";
    q("main").innerHTML = `<div class="cal-stats">${stat("worked", d.worked, "", c.worked_s)}${stat("target", d.target, "", c.target_s)}${stat("rest", d.rested, "", c.rested_s)}${stat("diff", c.diff || "–", c.diff ? cls(c.neg) : "", c.diff_s)}</div>` +
      `<div class="cal-dax"><div class="cal-axis day"><span class="cal-ticks">${axisHead(r)}</span></div>` +
      `<div class="cal-track big" style="--n:${r.hi - r.lo}">${blocks(segs, r)}${empty ? `<span class="cal-note ${noteCls(c)}">${empty}</span>` : ""}</div></div>` +
      legend();
  }

  /* ---------- An: totaluri pe un rând · harta zilelor · bandă cu 12 luni ---------- */
  function heatClass(d) {
    const c = [];
    if (d.future) c.push("fut");
    if (d.kind === "holiday" || d.kind === "concediu" || d.kind === "liber" || d.kind === "legal" || d.kind === "prior") c.push("k-" + d.kind);
    else if (d.kind === "weekend" && !(d.worked_s > 0)) c.push("we");
    if (d.kind === "work" || d.kind === "weekend" || d.worked_s > 0) {
      const v = d.diff_s;
      if (v !== null && v !== undefined && !(d.kind === "weekend" && !(d.worked_s > 0))) {
        const a = Math.abs(v), lvl = a < 300 ? 0 : a < 1800 ? 1 : a < 3600 ? 2 : a < 7200 ? 3 : 4;
        if (lvl) c.push((v > 0 ? "p" : "n") + lvl);
      }
    }
    return c.join(" ");
  }
  function renderYear(Y, box) {
    const days = Y.days || [];
    if (!days.length) { box.innerHTML = `<div class="empty">${P.t("cal.yearEmpty")}</div>`; return; }
    // totalul fiecărei luni: doar zilele încheiate (+ orele dinainte de aplicație); ziua în curs nu intră
    const mt = Array.from({ length: 12 }, () => ({ w: 0, t: 0, d: 0, n: 0 }));
    Object.entries(Y.prior || {}).forEach(([mm, p]) => { const x = mt[+mm - 1]; x.w += p.worked_s; x.t += p.target_s; x.d += p.diff_s; x.n++; });
    days.forEach(d => {
      const closed = d.closed !== undefined ? d.closed : !d.future;
      if (!closed) return;
      const m = mt[d.m - 1]; m.w += d.worked_s || 0; m.t += d.target_s || 0;
      if (d.diff_s !== null && d.diff_s !== undefined) { m.d += d.diff_s; m.n++; }
    });
    // 12 mini-calendare: numele lunii + totalul ei deasupra, zilele L–D cu numărul zilei în bulină
    let months = "";
    for (let mi = 1; mi <= 12; mi++) {
      const md = days.filter(d => d.m === mi); if (!md.length) continue;
      const m = mt[mi - 1], tot = m.n ? (Math.abs(m.d) < 60 ? P.t("cal.even") : fdiff(m.d)) : "–", tcls = m.n ? (Math.abs(m.d) < 60 ? "muted" : cls(m.d < 0)) : "muted";
      let cells = "";
      md.forEach((d, i) => {
        // doar ce contează: diferența zilei (cu lucrat dacă n-are diferență), altfel motivul (sărbătoare / concediu / lipsă)
        const extra = d.diff_s !== null && d.diff_s !== undefined && (d.worked_s > 0 || d.missing) ? (d.missing ? P.t("cal.noPunch") : fdiffs(d.diff_s))
          : d.worked_s > 0 ? fhs(d.worked_s) : (d.holiday_name || P.KIND[d.kind] || "");
        cells += `<button class="hc ${heatClass(d)}" data-iso="${d.iso}" style="${i === 0 ? `grid-column-start:${d.wd + 1};` : ""}--c:${d.m + i / 8}" ` +
          `${tip(extra ? `${dlabel(d.iso)} · ${extra}` : dlabel(d.iso))}><span>${d.d}</span></button>`;
      });
      months += `<div class="cal-mo${P.period.m === mi ? " cur" : ""}"><button class="mh" data-m="${mi}" ${tip(m.w ? P.t("cal.workedTip", { t: fhs(m.w) }) : P.t("cal.noData"))}>` +
        `<span class="mn">${P.RO_MON[mi - 1]}</span><b class="num ${tcls}">${tot}</b></button>` +
        `<div class="mw">${P.t("wd.letter").map(w => `<i>${w}</i>`).join("")}</div><div class="md">${cells}</div></div>`;
    }
    const sw = ["n4", "n3", "n2", "n1", "", "p1", "p2", "p3", "p4"].map(c => `<i class="hc ${c}"></i>`).join("");
    const legend = `<div class="cal-hlegend"><span class="sc"><span>${P.t("cal.under")}</span>${sw}<span>${P.t("cal.over")}</span></span>` +
      `<span class="it"><i class="hc we"></i>${P.t("cal.weekend")}</span><span class="it"><i class="hc k-holiday"></i>${P.t("cal.holiday")}</span>` +
      `<span class="it"><i class="hc k-concediu"></i>${P.t("cal.concediu")}</span><span class="it"><i class="hc k-liber"></i>${P.t("cal.legal")}</span><span class="it"><i class="hc k-prior"></i>${P.t("cal.prior")}</span></div>`;
    box.innerHTML =
      `<div class="cal-yr"><div class="cal-ytot"><span>${P.t("cal.yearWorked", { w: esc(Y.worked), t: esc(Y.target) })}</span>` +
      `<span>${P.t("cal.yearDiff", { c: cls(Y.diff_neg), d: esc(Y.diff) })}</span></div>` +
      `<div class="cal-mos">${months}</div>${legend}</div>`;
    box.querySelectorAll(".hc[data-iso]").forEach(b => b.onclick = () => { P.sel = b.dataset.iso; setAnchor(b.dataset.iso); P.nav("calendar/zi"); });
    box.querySelectorAll(".cal-mo .mh").forEach(b => b.onclick = () => { P.sel = null; setAnchor(`${Y.year}-${pad(+b.dataset.m)}-01`); P.nav("calendar/luna"); });
  }

  /* ---------- panoul zilei ---------- */
  function closeDay() { if (built) q("detail").classList.remove("open"); }
  // „Alt motiv”: câmpul de notă apare doar atunci; mesajul „Salvat” rămâne câteva secunde peste redesenarea panoului
  let draft = null, flash = null;
  const say = (t, iso) => { flash = { t, iso, until: Date.now() + 4000 }; };
  async function showDay(iso) {
    const my = ++showDay.seq || (showDay.seq = 1);
    const d = await P.api().day(iso);
    if (my !== showDay.seq || !mounted) return;
    const f = findDay(iso), locked = !!((f ? f.ds : anchorDs) || {}).locked, dis = locked ? "disabled" : "";
    if (view === "zi") renderDayMain(d, iso);
    const c = d.cell;
    const xt = (s, signed) => typeof s === "number" ? P.tipAttr(signed ? P.fmt.fdiffs(s) : P.fmt.fhs(s)) : "";
    // pontările ca INTERVALE (08:24–14:31 lucru 6:07): jumătate din rânduri față de evenimente separate;
    // ✕ șterge pontarea de la începutul intervalului. Ultimul REST al unei zile = plecarea.
    const ev = d.events, isToday = iso === todayIso(), sec = t => { const [h, m, s] = t.split(":").map(Number); return h * 3600 + m * 60 + (s || 0); };
    const nowSec = (() => { const n = new Date(); return n.getHours() * 3600 + n.getMinutes() * 60 + n.getSeconds(); })();
    // duratele intervalelor taie la minute întregi pe total cumulat, ca suma lor să fie exact „Lucrat” / „Pauză” de sus
    const cum = { WORK: 0, REST: 0 };
    const evs = ev.map((e, i) => {
      const next = ev[i + 1], last = !next, work = e.kind === "WORK";
      const tipDel = P.t("ui.delete");
      const del = `<button class="x" title="${tipDel}" data-t="${e.t}" ${dis}>✕</button>`;
      if (last && !work) return `<div class="cal-ivr leave"><i class="cal-b mut"></i><span class="num">${e.time.slice(0, 5)}</span><span class="what">${P.t("cal.leave")}</span><span></span>${del}</div>`;
      const endS = next ? sec(next.time) : (isToday && work ? nowSec : null);
      const end = next ? next.time.slice(0, 5) : (isToday && work ? P.t("cal.now") : "?");
      let dur = "", durTip = "";
      if (endS !== null) {
        durTip = P.tipAttr(P.fmt.fhs(Math.max(0, endS - sec(e.time))));
        const before = cum[e.kind]; cum[e.kind] += Math.max(0, endS - sec(e.time));
        dur = fh((Math.floor(cum[e.kind] / 60) - Math.floor(before / 60)) * 60);
      }
      return `<div class="cal-ivr"><i class="cal-b ${work ? "w" : "r"}"></i>` +
        `<span class="num">${e.time.slice(0, 5)}–${end}</span><span class="what">${work ? P.t("cal.ivWork") : P.t("cal.ivRest")}</span><span class="num dur" ${durTip}>${dur}</span>${del}</div>`;
    }).join("") || `<div class="muted cal-noev">${P.t("cal.noEv")}</div>`;
    const OFFL = { "": P.t("off.work"), CONCEDIU: P.t("off.concediu"), LEGAL: P.t("off.legal") };
    if (d.off === "LIBER") OFFL.LIBER = P.t("off.liber");          // zile vechi marcate „Liber”: rămân vizibile
    // ciorna (tip / motiv / text) rămâne până apeși Salvează, chiar dacă panoul se redesenează
    const dr = draft && draft.iso === iso ? draft : null;
    const curOff = dr && dr.o !== undefined ? dr.o : (d.off || "");
    const offBtns = Object.keys(OFFL).map(k =>
      `<button data-off="${k}" ${dis} class="${curOff === k ? "on" : ""}" ${k === "LEGAL" ? `title="${esc(P.t("off.legalTip"))}"` : k === "CONCEDIU" ? `title="${esc(P.t("off.concediuTip"))}"` : ""}>${OFFL[k]}</button>`).join("");
    // motive legale (Codul muncii, art. 153) cu numărul de zile la care ai dreptul
    // valoarea salvată în notă rămâne MEREU textul românesc (canonic); eticheta afișată se traduce după valoare (reasonLabel)
    const REASONS = REASONS_RO.map((t, i) => [t, REASON_DAYS[i]]);
    const curR = d.note || "", inList = REASONS.some(r => r[0] === curR);
    const sel = dr ? dr.v : (inList ? curR : curR ? "__alt" : "");
    const alt = sel === "__alt";                                        // motiv în afara listei: apare câmpul de scris
    const legal = curOff === "LEGAL";
    const showNote = !legal || alt;
    const noteVal = dr && dr.n !== undefined ? dr.n : (legal && inList ? "" : d.note || "");
    const reasonRow = legal
      ? `<div class="cal-frow"><select class="in-t cal-note-in" data-r="reasonS" ${dis}><option value="">${P.t("reason.pick")}</option>` +
        REASONS.map(([t, n]) => `<option value="${esc(t)}" ${t === sel ? "selected" : ""}>${esc(reasonLabel(t))} · ${P.tn(n, "day.one", "day.many")}</option>`).join("") +
        `<option value="__alt" ${alt ? "selected" : ""}>${P.t("reason.alt")}</option></select></div>` : "";
    const hideAdd = curOff ? ' style="display:none"' : "";   // WORK/REST are sens doar la zi normală
    // rezumat read-only al zilei SALVATE (nu al ciornei): tip + motiv („Familie · Deces …”), apoi nota completă pe mai multe rânduri
    const SUM = { work: P.t("cal.sum.work"), missing: P.t("cal.sum.missing"), holiday: P.t("cal.holidayLong"), weekend: P.t("cal.weekend"), prior: P.t("cal.prior") };   // etichetele „Odihnă/Familie/Liber” vin din OFFL
    const typeLbl = c.kind === "holiday" ? SUM.holiday + (c.holiday_name ? " · " + c.holiday_name : "") : c.kind === "prior" ? SUM.prior
      : d.off && OFFL[d.off] ? OFFL[d.off] : c.kind === "weekend" ? SUM.weekend : c.missing ? SUM.missing : SUM.work;
    const savedNote = (d.note || "").trim(), noteIsReason = d.off === "LEGAL";       // la Familie nota ESTE motivul → pe aceeași linie cu tipul
    const sumHead = typeLbl + (noteIsReason && savedNote ? " · " + reasonLabel(savedNote) : "");
    const summary = `<div class="cal-sum" data-r="sum"><div class="cal-sum-t">${esc(sumHead)}</div>` +
      (savedNote && !noteIsReason ? `<div class="cal-sum-n" data-r="sumN" data-scroll-ok>${esc(savedNote)}</div>` : "") + `</div>`;
    q("detailIn").innerHTML =
      `<div class="dh"><button class="btn alt back" data-r="backD">← ${P.t("ui.back")}</button><div><h3>${dlong(iso)}</h3></div>` +
      `<button class="x" data-r="closeD" title="${esc(P.t("ui.close"))}">✕</button></div>` +
      // două coloane (stânga: tip + valori; dreapta: adăugare + notă + pontări); pe ferestre late sunt „display: contents” = o singură coloană
      `<div class="dcol l">` + summary +
      (locked ? `<div class="locknote">${P.ICON("lock")}${P.t("cal.lockedNote")}</div>` : "") +
      `<div class="seg cal-off" data-r="offSeg">${offBtns}</div>` + reasonRow +      // tipul zilei, primul sub titlu
      `<div class="kv"><div><small>${P.ICON("check")}${P.t("cal.stat.worked")}</small><b class="num" ${xt(c.worked_s)}>${d.worked}</b></div><div><small>${P.ICON("flag")}${P.t("cal.stat.target")}</small><b class="num" ${xt(c.target_s)}>${d.target}</b></div>` +
      `<div><small>${P.ICON("cup")}${P.t("cal.stat.rest")}</small><b class="num" ${xt(c.rested_s)}>${d.rested}</b></div><div><small>${P.ICON("refresh")}${P.t("cal.stat.diff")}</small><b class="num ${cls(c.neg)}" ${xt(c.diff_s, true)}>${c.diff || "–"}</b></div></div>` +
      `</div><div class="dcol r">` +
      `<div class="cal-frow"${hideAdd}><input class="in-t num" data-r="newT" type="text" inputmode="numeric" maxlength="5" placeholder="HH:MM" value="08:00" ${dis}>` +
      `<div class="seg" data-r="newK"><button data-k="WORK" class="on" ${dis}>${P.t("seg.work")}</button><button data-k="REST" ${dis}>${P.t("seg.rest")}</button></div>` +
      `<button class="btn" data-r="addE" ${dis}>${P.t("cal.add")}</button></div>` +
      `<div class="cal-frow"><input class="in-t cal-note-in" data-r="noteT" type="text" maxlength="500" placeholder="${esc(legal ? P.t("cal.ph.reason") : P.t("cal.ph.note"))}" value="${esc(noteVal)}" ${showNote ? "" : 'style="display:none"'} ${dis}>` +
      `<button class="btn alt" data-r="saveN" ${dis}>${P.t("cal.save")}</button></div><div class="msg" data-r="dmsg" hidden></div>` +
      // pontările stau în coloana din dreapta, sub adăugare (acolo e loc liber pe fereastra minimă; 17.12);
      // pe ferestre late (o singură coloană) `order` le păstrează imediat după valori, ca înainte
      `<div class="cal-ivl" data-r="evs" data-scroll-ok>${evs}</div></div>`;
    q("detail").classList.add("open");
    // dacă nota nu încape în spațiul rămas (fereastră mică), se taie pe rânduri; textul întreg rămâne în tooltip
    requestAnimationFrame(() => { const n = q("sumN"); if (n && n.scrollHeight > n.clientHeight + 1) n.dataset.tip = savedNote; });
    // lista de intervale: estompare jos cât mai sunt rânduri ascunse (dispare când ajungi la capăt)
    const lst = q("evs"), fade = () => { lst.classList.toggle("more", lst.scrollHeight > lst.clientHeight + 1);
      lst.classList.toggle("end", lst.scrollTop + lst.clientHeight >= lst.scrollHeight - 1); };
    lst.onscroll = fade; requestAnimationFrame(fade);
    q("closeD").onclick = q("backD").onclick = () => { draft = null; P.sel = null; closeDay(); el.querySelectorAll(".cell.sel,.cal-row.sel").forEach(x => x.classList.remove("sel")); };
    const msg = (t, ok) => { const e = q("dmsg"); e.hidden = false; e.textContent = t; e.className = "msg " + (ok ? "pos" : "neg"); };
    const fail = r => msg((r && r.error) || P.t("cal.err.fail"));
    const refresh = async () => { P.changed(); await P.poll(); };
    q("evs").querySelectorAll("[data-t]").forEach(b => b.onclick = async () => {
      const r = await P.api().delete_event(b.dataset.t); r.ok ? refresh() : fail(r);
    });
    let kind = "WORK";
    q("newK").querySelectorAll("button").forEach(b => b.onclick = () => {
      kind = b.dataset.k; q("newK").querySelectorAll("button").forEach(x => x.classList.toggle("on", x === b));
    });
    q("addE").onclick = async () => {
      const t = q("newT").value.trim();
      if (!/^([01]?\d|2[0-3]):[0-5]\d$/.test(t)) return msg(P.t("cal.err.time"));
      const r = await P.api().add_event(`${iso}T${t.padStart(5, "0")}:00`, kind); r.ok ? refresh() : fail(r);
    };
    const rs = q("reasonS");
    const nt = q("noteT");
    nt.oninput = () => { draft = { iso, o: curOff, v: rs ? rs.value : "", n: nt.value }; };
    if (rs) rs.onchange = () => {              // doar alege; nu salvează până nu apeși Salvează
      draft = { iso, o: curOff, v: rs.value, n: nt.value };
      nt.style.display = rs.value === "__alt" ? "" : "none";
      if (rs.value === "__alt") nt.focus();
      const m = q("dmsg"); m.hidden = true;
    };
    q("saveN").onclick = async () => {
      let text = nt.value;
      if (rs) {
        if (!rs.value) return msg(P.t("cal.err.pick"));
        if (rs.value === "__alt") { text = nt.value.trim(); if (!text) return msg(P.t("cal.err.write")); }
        else text = rs.value;
      }
      if (curOff !== (d.off || "")) {                  // tipul zilei se salvează tot cu Salvează
        const r0 = await P.api().set_day_off(iso, curOff || null);
        if (!r0.ok) return fail(r0);
      }
      const r = await P.api().set_note(iso, text);
      if (!r.ok) return fail(r);
      draft = null; say(P.t("cal.saved"), iso); refresh();
    };
    q("offSeg").querySelectorAll("button").forEach(b => b.onclick = () => {   // doar alege tipul; nu salvează până nu apeși Salvează
      draft = { iso, o: b.dataset.off, v: sel, n: dr ? dr.n : undefined };
      showDay(iso);
    });
    if (flash && flash.iso === iso && Date.now() < flash.until) msg(flash.t, true);
  }

  P.on("data", () => { if (mounted) load(false); });
  P.on("refresh", () => { if (mounted) load(false); });
  P.router.register("calendar", {
    mount(root, sub, fresh) {
      if (!built) build(root);
      // intrare în cascadă (P.enter): bara de sus doar la deschiderea ecranului, panoul și la schimbarea vederii; nu la reîmprospătări
      if (fresh) P.enter([...(fresh === "enter" ? [root.querySelector(".toolbar")] : []), q("wrap")]);
      const entering = !mounted, prev = view;
      mounted = true;
      view = VIEWS.includes(sub) ? sub : "luna";
      // vederea Zi ține ziua „selectată” doar pentru ea; la trecerea pe Lună/Săptămână panoul nu rămâne deschis
      if (prev === "zi" && view !== "zi") { P.sel = null; closeDay(); }
      seg.set(view);
      const pm = `${P.period.y}-${pad(P.period.m)}`;
      if (P.sel) setAnchor(P.sel);
      else if (entering || monthKey(anchor) !== pm) setAnchor(todayIso().startsWith(pm) ? todayIso() : pm + "-01");
      load(true);
    },
    unmount() { mounted = false; closeDay(); },
    reset() { built = false; draft = null; sets = []; anchorDs = null; if (el) el.innerHTML = ""; },
  });
})();
