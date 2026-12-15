/* stats.js — ecranul „Statistici": un rând sus (◂ perioadă ▸ · sub-file · acțiuni) și sub-filele Prezentare · Zile · Grafice.
   Rute: stats/prezentare | stats/zile | stats/grafice (An e acum în Calendar › An). Perioada (P.period) rămâne la schimbarea sub-filei.
   REGULĂ: fără derulare — fiecare sub-filă încape în 720×540; ce nu încape se împarte (Zile pe săptămâni, Grafice câte unul). */
(function () {
  "use strict";
  const { esc, fh, fhs, fdiff, fdiffs, hhmm, fnum, cls, dshort, dlabel } = P.fmt;
  const tip = P.tipAttr;
  const SUBS = ["prezentare", "zile", "grafice"];
  const FILTERS = () => ["toate", "abateri", "fara", "libere"].map(id => ({ id, label: P.t("st.f." + id) }));
  const CHARTS = () => ["cron", "diff", "evol", "pauze"].map(id => ({ id, label: P.t("st.c." + id) }));
  let el = null, built = false, mounted = false, sub = "prezentare", filter = "toate", chart = "cron";
  let per = null, tabs = null, flt = null, cseg = null, month = null, dash = null, token = 0, pendingFx = "", resizeBound = false;
  const weekSel = {};          // săptămâna aleasă în Zile, pe lună ("2026-11" → index)

  const q = k => el.querySelector(`[data-r="${k}"]`);
  const empty = t => `<div class="empty">${t}</div>`;
  const isCurMonth = () => { const n = new Date(); return P.period.y === n.getFullYear() && P.period.m === n.getMonth() + 1; };
  const mkey = () => `${P.period.y}-${P.period.m}`;

  function build(root) {
    el = root;
    root.classList.add("st-root");
    const act = (r, icon, label) => `<button class="pill-btn" data-r="${r}" data-lbl="${label}">${P.ICON(icon)}<span class="st-lbl" data-r="${r}Txt">${label}</span></button>`;
    // sub-file în stânga, acțiuni + perioada în dreapta (totalul de recuperat e în cardul din Prezentare, nu și aici)
    root.innerHTML = `<div class="toolbar st-head"><div data-r="tabs"></div><div class="grow"></div>
        <div class="acts" data-r="acts">${act("export", "down", P.t("st.export"))}${act("report", "doc", P.t("st.report"))}${act("lock", "lock", P.t("st.lock"))}</div><div data-r="per"></div></div>
      <div class="panel st-panel">
        <div class="st-view" data-v="prezentare"></div>
        <div class="st-view" data-v="zile">
          <div class="st-bar"><div data-r="weeks"></div><div class="grow"></div><div data-r="flt"></div></div>
          <div class="st-tblwrap" data-r="days"></div>
        </div>
        <div class="st-view" data-v="grafice">
          <div class="st-bar"><div data-r="cseg"></div><div class="grow"></div><div class="st-legend" data-r="legend"></div></div>
          <div class="st-cv" data-r="cv"></div>
        </div>
      </div>`;
    per = P.ui.period(shift, () => { const n = new Date(); P.period = { y: n.getFullYear(), m: n.getMonth() + 1 }; load(); });
    q("per").replaceWith(per.el);
    tabs = P.ui.tabs(SUBS.map(id => ({ id, label: P.t("st." + id) })),
      "prezentare", id => P.nav("stats/" + id));
    q("tabs").replaceWith(tabs.el);
    flt = P.ui.seg(FILTERS(), filter, id => { filter = id; renderDays(); });
    q("flt").replaceWith(flt.el);
    cseg = P.ui.seg(CHARTS(), chart, id => { chart = id; renderCharts(); });
    q("cseg").replaceWith(cseg.el);

    q("export").onclick = async () => {
      const r = await P.api().export_csv(P.period.y, P.period.m);
      if (r && r.ok) P.toast(P.t("st.exported", { path: r.path })); else if (r && r.error) P.toast(r.error, 6000);
    };
    q("report").onclick = async () => {
      const r = await P.api().open_report(P.period.y, P.period.m);
      if (r && r.ok) P.toast(P.t("st.reportOpen")); else P.toast((r && r.error) || P.t("st.reportFail"), 6000);
    };
    q("lock").onclick = async () => {
      const was = !!(month && month.locked);
      const r = await (was ? P.api().unlock_month(P.period.y, P.period.m) : P.api().lock_month(P.period.y, P.period.m));
      if (r && r.ok) { P.toast(P.t(was ? "st.unlocked" : "st.locked")); P.changed(); }
      else P.toast((r && r.error) || P.t("cal.err.fail"), 6000);
    };
    let rt = 0;
    if (!resizeBound) {
      resizeBound = true;
      window.addEventListener("resize", () => {
        if (!mounted || !built) return;
        P.ui.slide(tabs.el); setMonthTitle(); syncActTitles();
        clearTimeout(rt); rt = setTimeout(() => { if (sub === "grafice" && month) renderCharts(); }, 120);
      });
    }
    built = true;
  }
  // butoanele cu iconiță: titlu doar când eticheta e ascunsă (< 1000 px), altfel ar repeta textul de lângă iconiță
  function syncActTitles() {
    el.querySelectorAll(".acts .pill-btn").forEach(b => { if (innerWidth < 1000 && b.dataset.lbl) b.title = b.dataset.lbl; else b.removeAttribute("title"); });
  }
  const shift = n => {
    const d = new Date(P.period.y, P.period.m - 1 + n, 1); P.period = { y: d.getFullYear(), m: d.getMonth() + 1 };
    load();
  };

  // la ferestre înguste luna scurt („nov 2026”), ca să încapă și „Ai de recuperat” pe mijlocul barei
  function setMonthTitle() {
    if (!month) return;
    const t = innerWidth < 860 ? `${P.RO_MON3[P.period.m - 1]} ${P.period.y}` : P.fmt.monthTitle(P.period.y, P.period.m);
    per.setTitle(t, !!month.locked);
  }

  function showSub() {
    el.querySelectorAll(".st-view").forEach(v => v.classList.toggle("on", v.dataset.v === sub));
    tabs.set(sub);
  }

  async function load() {
    const my = ++token;
    let m, d = null;
    try { m = await P.month(P.period.y, P.period.m); } catch (e) { return; }
    if (sub === "prezentare") { try { d = await P.api().dashboard(); } catch (e) { d = null; } }
    if (my !== token) return;
    month = m; if (sub === "prezentare") dash = d;
    const locked = !!month.locked, lockLbl = P.t(locked ? "st.unlock" : "st.lock");
    setMonthTitle();
    q("lockTxt").textContent = lockLbl; q("lock").dataset.lbl = lockLbl; syncActTitles();
    q("lock").classList.toggle("is-locked", locked);
    q("lock").querySelector("use").setAttribute("href", locked ? "#i-unlock" : "#i-lock");
    if (sub === "prezentare") renderOverview();
    else if (sub === "zile") renderDays();
    else if (sub === "grafice") requestAnimationFrame(renderCharts);   // după afișare, ca să se știe dimensiunea panoului
    runFx();
  }
  // intrare în cascadă (P.enter) după primul desen al sub-filei: bara de sus (doar la deschiderea ecranului), panoul, apoi blocurile din sub-filă;
  // .st-fx pornește și barele/coloanele care „cresc” — doar atunci, nu la reîmprospătarea de 30 s
  function runFx() {
    if (!pendingFx) return;
    const first = pendingFx === "enter"; pendingFx = "";
    const view = el.querySelector(`.st-view[data-v="${sub}"]`), blocks = [];
    [...view.children].forEach(c => c.classList.contains("st-kpis") ? blocks.push(...c.children) : blocks.push(c));
    el.classList.add("st-fx"); clearTimeout(runFx.t); runFx.t = setTimeout(() => el.classList.remove("st-fx"), 1400);
    P.enter([...(first ? [el.querySelector(".st-head")] : []), el.querySelector(".st-panel"), ...blocks]);
  }

  /* ---------- Prezentare: 4 KPI · săptămâna · un rând de bilanț ---------- */
  /* mini-grafic (sparkline) pentru cardurile KPI: linie + arie fină + punct la ultima valoare */
  function spark(vals, color, tipText, trend) {
    if (!vals || vals.length < 2) return "";
    const W = 46, H = 20, lo = Math.min(...vals), hi = Math.max(...vals), sp = hi - lo || 1;
    const pt = vals.map((v, i) => [2 + i / (vals.length - 1) * (W - 4), H - 3 - (v - lo) / sp * (H - 6)]);
    const line = pt.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join(" "), lp = pt[pt.length - 1];
    return `<span class="st-sp" ${tip(tipText)}><svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" style="--c:${color}">` +
      `<path class="a" d="${line} L${lp[0].toFixed(1)} ${H} L${pt[0][0].toFixed(1)} ${H} Z"/><path class="l" d="${line}"/><circle cx="${lp[0].toFixed(1)}" cy="${lp[1].toFixed(1)}" r="2.2"/></svg>` +
      (trend ? `<i class="tr ${trend > 0 ? "pos" : "neg"}">${trend > 0 ? "▲" : "▼"}</i>` : "") + `</span>`;
  }
  function kpis() {
    const m = month, v = (dash && dash.vacation) || null;
    const past = (m.days || []).filter(d => !d.future && d.kind !== "prior");
    let acc = 0; const cumW = past.map(d => (acc += d.worked_s || 0) / 3600);
    const cumB = past.filter(d => typeof d.cum_s === "number").map(d => d.cum_s / 3600);
    const spW = spark(cumW, "var(--accent)", P.t("st.kpi.cumTip"));
    const spB = spark(cumB, "var(--green-solid)", P.t("st.kpi.monthTip", { x: P.roBalShort(m.diff_min) }), Math.sign(m.diff_min || 0));
    const wMin = P.fmt.hmToMin(m.worked) || 0, tMin = P.fmt.hmToMin(m.target) || 0;
    const pct = tMin > 0 ? Math.min(100, wMin / tMin * 100) : 0;
    const live = isCurMonth() && P.live && typeof P.live.total_prev_min === "number";
    const over = live ? (P.live.today_over_min || 0) : 0;
    const bal = P.roBal(live ? (typeof P.live.total_live_min === "number" ? P.live.total_live_min : P.live.total_prev_min) : m.final_min);
    const miss = m.missing || 0;
    const card = (i, h, big, bar, small) => `<section class="card st-kpi" style="--i:${i}"><h4><span class="hic">${P.ICON(["check", "refresh", "cal", "sun"][i])}</span>${h}</h4><div class="big">${big}</div>${bar || ""}<div class="small">${small}</div></section>`;
    let vac = card(3, P.t("st.kpi.vacation"), `<span class="num muted">–</span>`, "", "");
    if (v) {
      // concediul se acumulează lunar: mare = cât poți lua azi; dedesubt = cât vei avea la 31.12
      const now = v.available_now !== undefined ? v.available_now : v.remaining, end = v.year_end !== undefined ? v.year_end : v.remaining;
      const tot = Math.max(1, (v.entitled || 0) + (v.carried || 0));
      const up = Math.min(100, (v.used || 0) / tot * 100), ap = Math.max(0, Math.min(100 - up, now / tot * 100));
      vac = card(3, `${P.t("st.kpi.vacation")}${P.infoIcon(P.t("st.kpi.accrued", { a: fnum(v.accrued) }) + (v.planned ? P.t("st.kpi.planned", { n: fnum(v.planned) }) : ""))}`,
        `<span class="num">${fnum(now)}</span> <span class="st-unit">${P.t(now === 1 ? "st.kpi.dayToday" : "st.kpi.daysToday")}</span>`,
        `<div class="st-bar-t"><i class="u" style="width:${up.toFixed(1)}%"></i><i class="p" style="width:${ap.toFixed(1)}%"></i></div>`,
        P.t("st.kpi.vacLine", { e: fnum(end), u: fnum(v.used) }));
    }
    return card(0, `<span>${P.t("st.kpi.worked")}${P.infoIcon(P.t("st.kpi.workedInfo"))}</span>` + spW, `<span class="num" ${tip(fhs(m.worked_s))}>${esc(m.worked)}</span>`,
        `<div class="st-bar-t"><i class="w" style="width:${pct.toFixed(1)}%"></i></div>`, P.t("st.kpi.of", { t: esc(m.target), p: Math.round(pct) })) +
      card(1, P.t(bal.cls === "" ? "st.kpi.even" : bal.cls === "pos" ? "st.kpi.extra" : "st.kpi.toMake") + spB, `<span class="st-words ${bal.cls}" ${tip(fhs(Math.abs(live ? (typeof P.live.total_live_s === "number" ? P.live.total_live_s : P.live.total_prev_s) : m.final_s)))}>${esc(bal.val)}</span>`, "",
        live ? (over ? P.overTodayHtml(over, P.live.total_prev_min) : P.t("st.kpi.untilYesterday")) : P.t("st.kpi.atEnd")) +
      card(2, P.t("st.kpi.missing"), `<span class="num ${miss ? "neg" : ""}">${miss}</span>`, "", P.t(miss ? "st.kpi.missingN" : "st.kpi.missing0")) + vac;
  }

  function weekCard() {
    const D = dash; if (!D) return `<section class="card st-week"></section>`;
    const week = D.week || [];
    const mx = Math.max(3600, ...week.map(d => Math.max(d.worked_s || 0, d.target_s || 0)));
    const cols = week.map((d, i) => {
      const h = Math.min(100, (d.worked_s || 0) / mx * 100), t = (d.target_s || 0) / mx * 100;
      const kc = d.today ? "live" : (!d.future && d.diff_s !== null && d.diff_s < 0 ? "low" : "");
      const dfx = d.diff_s === null || d.diff_s === undefined ? "" : `<span class="num ${cls(d.diff_s < 0)}">${esc(d.diff)}</span>`;
      const wd = P.RO_WD[d.wd !== undefined ? d.wd : i];
      return `<button class="st-wcol ${d.today ? "today" : ""} ${d.future ? "future" : ""}" data-iso="${d.iso}" ${tip(`${dlabel(d.iso)} · ${d.worked_s ? fhs(d.worked_s) : (P.KIND[d.kind] || "–")}`)}>` +
        `<span class="wd">${wd[0].toUpperCase() + wd.slice(1)}</span>` +
        `<span class="wtrack"><i class="wfill ${kc}" style="--h:${h.toFixed(1)}%;--i:${i}"></i>${t > 0 ? `<i class="wtgt" style="--t:${t.toFixed(1)}%"></i>` : ""}</span>` +
        `<span class="wv num">${esc(d.worked || "–")}</span><span class="wdf">${dfx}</span></button>`;
    }).join("");
    const left = D.week_done ? P.t("st.week.done") : P.t("st.week.left", { t: esc(D.week_left) });
    return `<section class="card st-week" style="--i:4"><h4><span>${P.t("st.week.title")}${P.infoIcon(P.t("st.week.info"))}</span><span class="st-hsum num" ${tip(fhs(D.week_worked_s))}>` +
      P.t("st.week.sum", { w: esc(D.week_worked), t: esc(D.week_target), c: cls(D.week_diff_neg), d: esc(D.week_diff), left }) + `</span></h4>` +
      `<div class="st-wk7">${cols}</div></section>`;
  }

  function footLine() {
    const m = month, it = (l, v, c = "") => `<span>${l} <b class="num ${c}">${v}</b></span>`;
    return `<div class="st-foot">` +
      it(P.t("st.foot.vac"), m.concediu) + it(P.t("st.foot.liber"), m.liber) + it(P.t("st.foot.hol"), m.holidays) +
      (m.prior ? it(P.t("st.foot.prior", { d: esc(m.prior.until_label) }), P.t("st.foot.priorVal", { w: esc(m.prior.worked), t: esc(m.prior.target) })) : "") +
      it(P.t("st.foot.carried"), P.roBalShort(m.carried_min), m.carried_min ? cls(m.carried_neg) : "") + `</div>`;
  }

  function renderOverview() {
    const box = el.querySelector('[data-v="prezentare"]');
    box.innerHTML = `<div class="st-kpis">${kpis()}</div>${weekCard()}${footLine()}`;
    // puls ca pe ecranul Azi: oră întreagă recuperată azi / totalul ajuns la 0 (doar pentru luna curentă)
    if (isCurMonth() && P.live) {
      const live = P.live.total_live_min;
      if (renderOverview.live !== undefined && P.hourStep(live) > P.hourStep(renderOverview.live)) P.pulse(box.querySelector(".st-words"));
      renderOverview.live = live;
    }
    box.querySelectorAll(".st-wcol").forEach(b => b.onclick = () => P.goDay(b.dataset.iso));
  }

  /* ---------- Zile: tabel pe săptămâni (L–D, tăiate la lună) ---------- */
  const FREE = { holiday: 1, concediu: 1, liber: 1, legal: 1 };
  function weeksOf(m) {
    const off = m.days[0].wd, w = [];
    m.days.forEach(d => { const i = Math.floor((d.d - 1 + off) / 7); (w[i] = w[i] || []).push(d); });
    return w;
  }
  function defaultWeek(weeks) {
    const pick = iso => weeks.findIndex(w => w.some(d => d.iso === iso));
    if (P.sel) { const i = pick(P.sel); if (i >= 0) return i; }
    const t = weeks.findIndex(w => w.some(d => d.today)); if (t >= 0) return t;
    return isCurMonth() ? 0 : weeks.length - 1;
  }
  function renderDays() {
    if (!month) return;
    const m = month, box = q("days"), weeks = weeksOf(m), k = mkey();
    if (weekSel[k] === undefined || weekSel[k] >= weeks.length) weekSel[k] = defaultWeek(weeks);
    const wi = weekSel[k];
    const ws = P.ui.seg(weeks.map((w, i) => ({ id: String(i), label: w.length > 1 ? `${w[0].d}–${w[w.length - 1].d}` : String(w[0].d) })), String(wi),
      id => { weekSel[k] = +id; renderDays(); });
    q("weeks").replaceChildren(ws.el);
    const wk = weeks[wi];
    const rows = wk.filter(d => {
      if (d.future || d.kind === "prior" || (d.kind === "weekend" && !d.has)) return false;
      if (filter === "abateri") return !!d.diff && !d.zero;
      if (filter === "fara") return !!d.missing;
      if (filter === "libere") return !!FREE[d.kind];
      return true;
    });
    const showPrior = m.prior && filter === "toate" && wk.some(d => d.kind === "prior");
    let h = "";
    if (showPrior) h += `<tr class="prior-row"><td>${P.t("st.tbl.priorRow")} <span class="tag prior">1–${esc(m.prior.until_label)}</span></td><td class="num">–</td><td class="num">–</td><td class="num">${esc(m.prior.worked)}</td><td class="num">–</td><td class="num ${cls(m.prior.diff_min < 0)}">${esc(m.prior.diff)}</td></tr>`;
    let tw = 0, td = 0, tn = 0;
    for (const d of rows) {
      const tag = d.missing ? `<span class="tag missing">${P.t("st.tag.missing")}</span>` : (P.KIND[d.kind] ? `<span class="tag ${d.kind}">${P.KIND[d.kind].toLowerCase()}</span>` : "");
      h += `<tr data-iso="${d.iso}"${d.today ? ' class="st-today"' : ""}><td>${dshort(d.iso)}${tag}</td><td class="num">${d.arrival || "–"}</td><td class="num">${d.departure || "–"}</td>` +
        `<td class="num">${d.worked || "–"}</td><td class="num">${d.rested || "–"}</td><td class="num ${cls(d.neg)}">${d.diff || "–"}</td></tr>`;
      if (!d.today && d.diff_s !== null && d.diff_s !== undefined) { tw += d.worked_s || 0; td += d.diff_s; tn++; }   // totaluri: doar zile încheiate
    }
    if (!h) { box.innerHTML = empty(P.t("st.tbl.empty")); return; }
    const foot = tn ? `<tfoot><tr><td>${P.t("st.tbl.total")}</td><td></td><td></td><td class="num">${fh(tw)}</td><td></td><td class="num ${cls(td < 0)}">${fdiff(td)}</td></tr></tfoot>` : "";
    box.innerHTML = `<table class="st-tbl"><thead><tr><th>${P.t("st.tbl.day")}</th><th>${P.t("st.tbl.in")}</th><th>${P.t("st.tbl.out")}</th><th>${P.t("st.tbl.worked")}</th><th>${P.t("st.tbl.rest")}</th><th>${P.t("st.tbl.diff")}</th></tr></thead><tbody>${h}</tbody>${foot}</table>`;
    box.querySelectorAll("tr[data-iso]").forEach(tr => tr.onclick = () => P.goDay(tr.dataset.iso));
  }

  /* ---------- Grafice: unul pe ecran, desenat la dimensiunea panoului (fără deformare) ---------- */
  const lg = (c, t) => `<span><i class="${c}"></i>${t}</span>`;

  function chartTimeline(days, W, H) {
    const rows = days.filter(d => !d.future && (d.has || d.missing));
    if (!rows.length) return empty(P.t("st.chart.emptyCron"));
    let lo = 7 * 3600, hi = 19 * 3600;
    rows.forEach(d => d.segments.forEach(s => { lo = Math.min(lo, Math.floor(s.s / 3600) * 3600); hi = Math.max(hi, Math.ceil(s.e / 3600) * 3600); }));
    const L = 60, R = 52, top = 20, step = Math.min(34, (H - top) / rows.length), rh = Math.max(4, Math.min(22, step * .7));
    const x = s => L + (s - lo) / (hi - lo) * (W - L - R);
    const every = step >= 13 ? 1 : Math.ceil(13 / step);         // etichete rare dacă rândurile sunt foarte joase
    let g = "";
    for (let h = lo / 3600; h <= hi / 3600; h++) {
      const xx = x(h * 3600).toFixed(1);
      g += `<line class="grid" x1="${xx}" x2="${xx}" y1="14" y2="${H}"/><text class="ax" x="${xx}" y="10" text-anchor="middle">${String(h).padStart(2, "0")}</text>`;
    }
    rows.forEach((d, i) => {
      const y = top + i * step + (step - rh) / 2, cy = y + rh / 2 + 4, lab = dlabel(d.iso);
      g += `<g class="crow" data-iso="${d.iso}">` + (i % every === 0 ? `<text class="lbl" x="0" y="${cy.toFixed(1)}">${lab}</text>` : "");
      g += `<rect class="track" x="${L}" y="${y.toFixed(1)}" width="${W - L - R}" height="${rh.toFixed(1)}" rx="3"/>`;
      if (d.missing) g += `<text class="neg-t" x="${L + 8}" y="${cy.toFixed(1)}">${P.t("st.tag.missing")}</text>`;
      d.segments.forEach(s => {
        const c = s.k === "WORK" ? "c-work" : s.over ? "c-over" : "c-rest";
        const what = s.k === "WORK" ? P.t("st.leg.work") : s.over ? P.t("seg.over") : P.t("seg.rest");
        g += `<rect class="${c}" x="${x(s.s).toFixed(1)}" y="${y.toFixed(1)}" width="${Math.max(2, x(s.e) - x(s.s)).toFixed(1)}" height="${rh.toFixed(1)}" rx="3" ${tip(`${lab} · ${what} ${fhs(s.e - s.s)}`)}/>`;
      });
      if (d.diff && i % every === 0) g += `<text class="${d.neg ? "neg-t" : "pos-t"}" x="${W}" y="${cy.toFixed(1)}" text-anchor="end">${d.diff}</text>`;
      g += `</g>`;
    });
    return `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${g}</svg>`;
  }

  function chartDiff(days, W, H) {
    const n = days.length, L = 40, top = 12, bot = 22, pw = W - L - 6;
    const pts = days.filter(d => d.diff_s !== null && (d.has || d.target_s > 0));
    if (!pts.length) return empty(P.t("st.chart.emptyDays"));
    // scala se oprește la ±3h ca zilele normale să rămână vizibile; barele mai lungi sunt tăiate și etichetate
    const mx = Math.min(10800, Math.max(1800, Math.ceil(Math.max(...pts.map(d => Math.abs(d.diff_s))) / 1800) * 1800));
    const y0 = top + (H - top - bot) / 2, k = (H - top - bot - 24) / 2 / mx, bw = pw / n;
    let g = `<line class="grid" x1="${L}" x2="${W}" y1="${y0 - mx * k}" y2="${y0 - mx * k}"/><line class="grid" x1="${L}" x2="${W}" y1="${y0 + mx * k}" y2="${y0 + mx * k}"/>` +
      `<line class="zero" x1="${L}" x2="${W}" y1="${y0}" y2="${y0}"/>` +
      `<text class="ax" x="${L - 6}" y="${y0 - mx * k + 3}" text-anchor="end">+${fh(mx)}</text><text class="ax" x="${L - 6}" y="${y0 + 3}" text-anchor="end">0</text>` +
      `<text class="ax" x="${L - 6}" y="${y0 + mx * k + 3}" text-anchor="end">−${fh(mx)}</text>`;
    days.forEach((d, i) => {
      const cx = L + i * bw + bw / 2;
      g += `<text class="ax" x="${cx.toFixed(1)}" y="${H - 6}" text-anchor="middle">${d.d}</text>`;
      if (d.diff_s === null || !(d.has || d.target_s > 0)) return;
      const clipped = Math.abs(d.diff_s) > mx;
      const h = Math.max(1.5, Math.min(Math.abs(d.diff_s), mx) * k), yy = d.diff_s >= 0 ? y0 - h : y0;
      g += `<g class="crow" data-iso="${d.iso}"><rect class="${d.diff_s >= 0 ? "c-work" : "c-over"}" x="${(cx - bw * .32).toFixed(1)}" y="${yy.toFixed(1)}" width="${(bw * .64).toFixed(1)}" height="${h.toFixed(1)}" rx="2" ${tip(`${dlabel(d.iso)} · ${d.missing ? P.t("st.tag.missing") : fdiffs(d.diff_s)}`)}/>` +
        (clipped ? `<text class="${d.diff_s < 0 ? "neg-t" : "pos-t"}" x="${cx.toFixed(1)}" y="${(d.diff_s < 0 ? y0 + h + 12 : y0 - h - 4).toFixed(1)}" text-anchor="middle">${fdiff(d.diff_s)}</text>` : "") + `</g>`;
    });
    return `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${g}</svg>`;
  }

  function chartBalance(days, carried, W, H) {
    const pts = days.map((d, i) => ({ d, i })).filter(p => p.d.cum_s !== null);
    if (!pts.length) return empty(P.t("st.chart.emptyDays"));
    const n = days.length, L = 56, top = 28, bot = 22, pw = W - L - 14;
    // axa în ORE ÎNTREGI (−1 oră, −2 ore…, 0, +1 oră): limitele se rotunjesc la oră, pasul crește dacă sunt multe ore
    const vals = pts.map(p => p.d.cum_s).concat([0]);
    const hLo = Math.floor(Math.min(...vals) / 3600), hHi = Math.max(1, Math.ceil(Math.max(...vals) / 3600)) , step = Math.max(1, Math.ceil((hHi - hLo) / 8));
    const lo = hLo * 3600 - 600, hi = hHi * 3600 + 600;
    const hLbl = h => h === 0 ? "0" : `${h < 0 ? "−" : "+"}${Math.abs(h)} ${P.t(Math.abs(h) === 1 ? "st.chart.hour1" : "st.chart.hourN")}`;
    const X = i => L + (i + .5) / n * pw, Y = v => top + (hi - v) / (hi - lo) * (H - top - bot);
    let ticks = "";
    for (let h = hLo; h <= hHi; h++) if (h === 0 || (h % step === 0)) ticks += (h === 0 ? "" : `<line class="grid" x1="${L}" x2="${W}" y1="${Y(h * 3600).toFixed(1)}" y2="${Y(h * 3600).toFixed(1)}"/>`) +
      `<text class="ax" x="${L - 8}" y="${(Y(h * 3600) + 3).toFixed(1)}" text-anchor="end">${hLbl(h)}</text>`;
    const line = pts.map(p => `${X(p.i).toFixed(1)},${Y(p.d.cum_s).toFixed(1)}`).join(" ");
    const y0 = Y(0), x1 = X(pts[0].i), x2 = X(pts[pts.length - 1].i);
    const area = `${x1.toFixed(1)},${y0.toFixed(1)} ${line} ${x2.toFixed(1)},${y0.toFixed(1)}`;
    let g = `<defs><clipPath id="st-cu"><rect x="0" y="0" width="${W}" height="${y0.toFixed(1)}"/></clipPath><clipPath id="st-cd"><rect x="0" y="${y0.toFixed(1)}" width="${W}" height="${H}"/></clipPath></defs>` +
      ticks + `<line class="zero" x1="${L}" x2="${W}" y1="${y0}" y2="${y0}"/>` +
      `<polygon class="a-pos" points="${area}" clip-path="url(#st-cu)"/><polygon class="a-neg" points="${area}" clip-path="url(#st-cd)"/>` +
      `<polyline class="l-line" points="${line}"/>`;
    days.forEach((d, i) => { if (i % 2 === 0 || n < 20 || W > 700) g += `<text class="ax" x="${X(i).toFixed(1)}" y="${H - 6}" text-anchor="middle">${d.d}</text>`; });
    pts.forEach(p => {
      g += `<g class="crow" data-iso="${p.d.iso}"><circle class="${p.d.cum_s < 0 ? "dot-neg" : "dot-pos"}" cx="${X(p.i).toFixed(1)}" cy="${Y(p.d.cum_s).toFixed(1)}" r="4" ${tip(`${dlabel(p.d.iso)} · ${fdiffs(p.d.cum_s)}`)}/></g>`;
    });
    return `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${g}</svg>`;
  }

  function chartBreaks(days, brk, W, H) {
    const pts = days.map((d, i) => ({ d, i })).filter(p => !p.d.future && p.d.has);
    if (!pts.length) return empty(P.t("st.chart.emptyBreaks"));
    const n = days.length, L = 40, top = 16, bot = 22, pw = W - L - 6;
    const mx = Math.max(brk * 1.5, ...pts.map(p => p.d.rested_s));
    const Y = v => top + (1 - v / mx) * (H - top - bot), bw = pw / n;
    let g = `<line class="grid" x1="${L}" x2="${W}" y1="${Y(0)}" y2="${Y(0)}"/>` +
      `<line class="lim" x1="${L}" x2="${W}" y1="${Y(brk)}" y2="${Y(brk)}"/>` +
      `<text class="neg-t" x="${W}" y="${Y(brk) - 4}" text-anchor="end">${P.t("st.chart.limit", { t: fh(brk) })}</text>` +
      `<text class="ax" x="${L - 6}" y="${Y(0) + 3}" text-anchor="end">0</text>`;
    days.forEach((d, i) => g += `<text class="ax" x="${(L + i * bw + bw / 2).toFixed(1)}" y="${H - 6}" text-anchor="middle">${d.d}</text>`);
    pts.forEach(p => {
      const d = p.d, h = Math.max(1.5, d.rested_s / mx * (H - top - bot)), over = d.rested_s > brk;
      g += `<g class="crow" data-iso="${d.iso}"><rect class="${over ? "c-over" : "c-rest"}" x="${(L + p.i * bw + bw * .18).toFixed(1)}" y="${(Y(0) - h).toFixed(1)}" width="${(bw * .64).toFixed(1)}" height="${h.toFixed(1)}" rx="2" ${tip(`${dlabel(d.iso)} · ${P.t("st.chart.breakTip", { t: fhs(d.rested_s) })}`)}/></g>`;
    });
    return `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${g}</svg>`;
  }

  function renderCharts() {
    if (!month || sub !== "grafice") return;
    const m = month, brk = m.break_s, bm = Math.round(brk / 60), cv = q("cv");
    cv.innerHTML = "";
    const W = Math.max(200, Math.floor(cv.clientWidth)), H = Math.max(120, Math.floor(cv.clientHeight));
    const C = {
      cron: [lg("c-work", P.t("st.leg.work")) + lg("c-rest", P.t("st.leg.rest", { n: bm })) + lg("c-over", P.t("st.leg.over")), P.t("st.chart.cron"), () => chartTimeline(m.days, W, H)],
      diff: [lg("c-work", P.t("st.leg.above")) + lg("c-over", P.t("st.leg.below")), P.t("st.chart.diff"), () => chartDiff(m.days, W, H)],
      evol: [lg("c-over", P.t("st.leg.neg")) + lg("c-work", P.t("st.leg.pos")), P.t("st.chart.evol"), () => chartBalance(m.days, m.carried_s, W, H)],
      pauze: [lg("c-rest", P.t("st.leg.within")) + lg("c-over", P.t("st.leg.over")), P.t("st.chart.pauze"), () => chartBreaks(m.days, brk, W, H)],
    }[chart];
    q("legend").innerHTML = C[0] + P.infoIcon(C[1]);
    cv.innerHTML = C[2]();
    cv.querySelectorAll("[data-iso]").forEach(n => n.onclick = () => P.goDay(n.dataset.iso));
  }

  P.on("data", () => { if (mounted) load(); });
  P.on("refresh", () => { if (mounted) load(); });
  P.router.register("stats", {
    mount(root, s, fresh) {
      if (!built) build(root);
      if (s === "an") { P.nav("calendar/an"); return; }     // „An” s-a mutat în Calendar
      sub = SUBS.includes(s) ? s : "prezentare";
      if (fresh) pendingFx = fresh;      // animația rulează după primul desen (load), nu la reîmprospătări
      mounted = true; showSub(); load();
      requestAnimationFrame(() => P.ui.slide(tabs.el));
    },
    unmount() { mounted = false; },
    reset() { built = false; month = null; dash = null; if (el) el.innerHTML = ""; renderOverview.live = undefined; },
  });
})();
