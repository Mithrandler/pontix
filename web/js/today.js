/* today.js — ecranul „Azi": pastilă status, ceas analogic cu inel, cronometru, rânduri uniforme, buton de comutare. */
(function () {
  "use strict";
  const { fh } = P.fmt;
  let built = false, el = null, tickT = null;
  const PAUSE_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="5" width="4" height="14" rx="1.2"/><rect x="14" y="5" width="4" height="14" rx="1.2"/></svg>';
  const PLAY_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.2v13.6a1 1 0 0 0 1.5.86l11-6.8a1 1 0 0 0 0-1.72l-11-6.8A1 1 0 0 0 8 5.2z"/></svg>';

  /* chenarele din ceas: potrivite pe text (getBBox + 9 unități), centrate pe x=100, max 84 unități; textul mare se micșorează până încape.
     La ecran ascuns getBBox dă 0 → întoarce false și se reîncearcă la următorul paint. */
  const BOX_MAX = 86, BOX_PAD = 7;      /* eticheta stării (LUCREZI / ÎN PAUZĂ): mărită 17.12 */
  const TM_DIGIT = 10.6, TM_COLON = 5.6, TM_PAD = 7, TM_BOX_MAX = 96;   /* cronometru: lățimea fixă a unei cifre / a lui „:” (unități SVG) */
  function fit(t, rect, meas, cy, h, base) {
    t.style.fontSize = meas.style.fontSize = "";
    let w = meas.getBBox().width;
    if (!(w > 0)) return false;
    if (w + 2 * BOX_PAD > BOX_MAX) {
      const px = (base * (BOX_MAX - 2 * BOX_PAD) / w).toFixed(2) + "px";
      t.style.fontSize = meas.style.fontSize = px; w = meas.getBBox().width;
    }
    const bw = Math.min(BOX_MAX, Math.ceil(w) + 2 * BOX_PAD);
    t.setAttribute("x", 100); t.setAttribute("y", cy);
    rect.setAttribute("x", 100 - bw / 2); rect.setAttribute("width", bw); rect.setAttribute("y", cy - h / 2); rect.setAttribute("height", h);
    return true;
  }

  function build(root) {
    el = root;
    root.innerHTML = `
      <div class="td-grid">
        <div class="tclock">
          <div class="clock" data-r="clock">
            <svg viewBox="0 0 200 200" aria-hidden="true">
              <circle class="ring-bg" cx="100" cy="100" r="94"/>
              <circle class="ring" data-r="ring" cx="100" cy="100" r="94" transform="rotate(-90 100 100)"/>
              <circle class="face" cx="100" cy="100" r="83"/>
              <g data-r="ticks"></g>
              <g class="datewin"><rect x="134" y="86" width="28" height="28" rx="5"/><text class="dmo" data-r="dateMo" x="148" y="93.5"></text><text class="dday" data-r="dateDay" x="148" y="105.5"></text></g>
              <g class="datewin lbwin"><rect data-r="lbR" x="58" y="57.5" width="84" height="21" rx="6"/><text data-r="statusText" x="100" y="68"></text></g>
              <g class="datewin tmwin"><rect data-r="tmR" x="62" y="117" width="76" height="28" rx="6"/><text data-r="worked" x="100" y="131"></text></g>
              <g data-r="hH"><path class="hd o" d="M97 108 L97 62 L100 50 L103 62 L103 108 Z"/><rect class="hd lume" x="98.6" y="64" width="2.8" height="28"/></g>
              <g data-r="hM"><path class="hd o" d="M97.5 108 L97.5 34 L100 24 L102.5 34 L102.5 108 Z"/><rect class="hd lume" x="99" y="36" width="2" height="52"/></g>
              <g data-r="hS"><line class="sec" x1="100" y1="120" x2="100" y2="36"/><circle class="pin2" cx="100" cy="30" r="5"/></g>
              <circle class="pin" cx="100" cy="100" r="4"/>
            </svg>
          </div>
        </div>
        <dl class="tright">
          <div class="row" style="--i:1"><dt><span class="ico">${P.ICON("check")}</span><span>${P.t("today.worked")}</span></dt><dd><b class="num" data-r="prog">0:00 / 8:00</b><small data-r="progD"></small></dd></div>
          <div class="row" style="--i:2"><dt><span class="ico">${P.ICON("cup")}</span><span>${P.t("today.rest")}</span></dt><dd><b class="num" data-r="rest">0:00 / 0:30</b></dd></div>
          <div class="row" style="--i:3"><dt><span class="ico">${P.ICON("refresh")}</span><span data-r="totalLbl">…</span></dt><dd><b class="num" data-r="total">–</b><small class="num" data-r="totalD"></small></dd></div>
          <div class="row prog" data-r="progRow" hidden><dt><span class="ico">${P.ICON("clock")}</span><span>${P.t("today.program")}</span></dt><dd><b class="num" data-r="progSched"></b><small class="neg" data-r="progLate"></small></dd></div>
        </dl>
          <div class="sclock" data-r="sclock">
            <div class="miner">${P.MINER ? P.MINER.work + P.MINER.rest : ""}</div><i class="sc-sep" aria-hidden="true"></i>
            <button data-r="toggle" class="rbtn" type="button" disabled><span class="ri" data-r="toggleI"></span><span class="rl" data-r="toggleM">${P.t("today.shortWork")}</span><span class="rs" data-r="toggleS"></span></button><i class="sc-sep" aria-hidden="true"></i>
            <div class="smith">${P.SMITH ? P.SMITH.work + P.SMITH.rest + P.SMITH.sit : ""}</div>
          </div>
        <div class="tfoot" data-r="leftRow" hidden><div class="c3" data-r="c3"></div></div>
      </div>`;
    const r = k => root.querySelector(`[data-r="${k}"]`);
    let t = "";
    for (let i = 0; i < 60; i++) {
      const a = i * 6 * Math.PI / 180, big = i % 5 === 0, r1 = big ? 71 : 74, r2 = 78;
      t += `<line class="tk ${big ? "big" : ""}" x1="${(100 + r1 * Math.sin(a)).toFixed(2)}" y1="${(100 - r1 * Math.cos(a)).toFixed(2)}" x2="${(100 + r2 * Math.sin(a)).toFixed(2)}" y2="${(100 - r2 * Math.cos(a)).toFixed(2)}"/>`;
    }
    for (const n of [1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12]) {      // fără 3: acolo e fereastra cu data
      const a = n * 30 * Math.PI / 180;
      t += `<text class="cn ${n % 3 === 0 ? "q" : ""}" x="${(100 + 59.5 * Math.sin(a)).toFixed(1)}" y="${(100 - 59.5 * Math.cos(a)).toFixed(1)}">${n}</text>`;
    }
    r("ticks").innerHTML = t;
    /* ceas analogic: secundarul se mișcă lin (singura mișcare continuă) */
    const rot = (k, deg) => r(k).setAttribute("transform", `rotate(${deg.toFixed(2)} 100 100)`);
    const MONTHS = P.t("mon.clock");
    let dateKey = "";
    const tick = () => {
      const n = new Date(), dk = n.getDate() + "-" + n.getMonth();
      if (dk !== dateKey) { dateKey = dk; r("dateMo").textContent = MONTHS[n.getMonth()]; r("dateDay").textContent = n.getDate(); }
      const s = n.getSeconds() + n.getMilliseconds() / 1000, m = n.getMinutes() + s / 60, h = (n.getHours() % 12) + m / 60;
      rot("hS", s * 6); rot("hM", m * 6); rot("hH", h * 30);
    };
    tick(); clearInterval(tickT); tickT = setInterval(tick, 50);
    r("toggle").onclick = e => { e.stopPropagation(); onToggle(); };
    // decis (varianta A): tot cardul cronometrului e butonul de comutare
    r("sclock").onclick = () => { if (!r("toggle").disabled) onToggle(); };
    built = true;
    if (document.fonts) document.fonts.addEventListener("loadingdone", () => { paint.lbFit = false; });   // fontul se încarcă după primul paint → chenarele se potrivesc din nou
    if (P.live) paint(P.live);
  }

  function paint(s) {
    if (!built) return;
    const r = k => el.querySelector(`[data-r="${k}"]`);
    const st = s.status || "none";
    // starea (în placa cronometrului): culoarea urmează starea; la schimbare, cifrele și placa „se aprind” scurt
    const sc = r("sclock");
    if (sc.dataset.st !== undefined && sc.dataset.st !== st) { sc.classList.remove("glow"); void sc.offsetWidth; sc.classList.add("glow"); const ck = r("clock"); ck.removeAttribute("data-glow"); void ck.getBoundingClientRect(); ck.setAttribute("data-glow", ""); }
    sc.dataset.st = st; r("clock").dataset.st = st;
    // cronometrul din ceas: toate cifrele de aceeași mărime, fiecare într-o celulă de lățime fixă (nimic nu se mută la schimbarea secundei),
    // grupul întreg centrat pe x=100; secundele (ultimul grup, cu „:” dinainte) păstrează culoarea mai închisă
    const wk = String(s.worked), E = P.fmt.esc, lastC = wk.lastIndexOf(":");
    if (paint.wk !== wk) {
      const widths = [...wk].map(c => c === ":" ? TM_COLON : TM_DIGIT), total = widths.reduce((a, b) => a + b, 0);
      let x = 100 - total / 2, h = "";
      [...wk].forEach((c, i) => { h += `<tspan x="${(x + widths[i] / 2).toFixed(2)}"${i >= lastC && lastC > 0 ? ' class="s"' : ""}>${E(c)}</tspan>`; x += widths[i]; });
      r("worked").innerHTML = h;
      if (paint.wkLen !== wk.length) {      // chenarul se potrivește doar când se schimbă numărul de caractere (practic niciodată)
        paint.wkLen = wk.length;
        const bw = Math.min(TM_BOX_MAX, Math.ceil(total) + 2 * TM_PAD);
        r("tmR").setAttribute("x", (100 - bw / 2).toFixed(2)); r("tmR").setAttribute("width", bw);
      }
      paint.wk = wk;
    }
    const rest = r("rest"); rest.textContent = `${s.rested.slice(0, 5).replace(/^0/, "")} / ${fh(s.break_s)}`; rest.className = "num " + (s.rest_over ? "neg" : "");
    // totalul „live”: până ieri + overtime-ul de azi (ziua în curs nu se scade cât e sub 8 h)
    const live = typeof s.total_live_min === "number" ? s.total_live_min : s.total_prev_min;
    const bal = P.roBal(live), tt = r("total");
    const od = P.overTodayHtml(s.today_over_min || 0, s.total_prev_min), tdEl = r("totalD");
    if (tdEl.innerHTML !== od) tdEl.innerHTML = od;
    // culoarea (roșu de recuperat / verde în plus / alb la zi) se pune direct; evidențierea doar când valoarea chiar se schimbă
    // culoare stabilă (fără evidențiere la fiecare minut); pulsul doar când totalul ajunge la o oră FIXĂ (5 ore, 4 ore…) sau la 0
    tt.className = "num " + bal.cls + (tt.classList.contains("pulse") ? " pulse" : "");
    // decis: orele pe un rând, minutele dedesubt, fără „și” / „de” („5 ore” / „40 minute”); la zi → textul normal
    const bA = Math.abs(Math.round(live)), bH = Math.floor(bA / 60), bM = bA % 60;
    const unit = (n, one, many) => `${n} ${n === 1 ? P.t(one) : P.t(many)}`;
    const balHtml = !bal.cls ? bal.val : [bH ? unit(bH, "u.h1", "u.hN") : "", bM ? unit(bM, "u.m1", "u.mN") : ""].filter(Boolean).join("<br>");
    if (tt.innerHTML !== balHtml) tt.innerHTML = balHtml;
    if (paint.live !== undefined && P.hourStep(live) > P.hourStep(paint.live)) P.pulse(tt, P.hourStep(live) - P.hourStep(paint.live));
    paint.live = live;
    r("totalLbl").textContent = bal.lbl;
    // ținta reală de azi: 0 în weekend / sărbători / concediu (atunci nu arătăm „/ 8:00”, ci motivul)
    const tgt = typeof s.today_target_s === "number" ? s.today_target_s : s.target_s;
    const pct = tgt > 0 ? Math.min(100, s.worked_s / tgt * 100) : 0;
    r("prog").textContent = tgt > 0 ? `${fh(s.worked_s)} / ${fh(tgt)}` : fh(s.worked_s);
    // valorile exacte (cu secunde) la hover pe rând; pe ecran rămân minute întregi
    const exact = (k, t) => { const row = r(k).closest(".row"); if (row) row.dataset.tip = t; };
    exact("prog", P.fmt.fhs(s.worked_s));
    exact("rest", P.fmt.fhs(s.rested_s));
    if (typeof s.total_live_s === "number") exact("total", P.fmt.fhs(Math.abs(s.total_live_s)));
    // panoul de jos: „Program” + două coloane (Faci 8 ore la … / Poți pleca la …) cu pauza rămasă pe mijloc
    const ceilMin = x => Math.ceil(x / 60) * 60, lr = r("leftRow");
    const hasLeft = tgt > 0 && st !== "none" && typeof s.work_left_s === "number";
    const idle = tgt > 0 && st === "none";          // nepontat într-o zi de lucru: aceleași două plăci, cu „–:–” (așezarea nu se schimbă la prima pontare)
    lr.hidden = !hasLeft && !idle; if (!hasLeft) r("progRow").hidden = true;
    if (idle) {
      const c3 = r("c3"), tl = tgt % 3600 === 0 ? P.tn(tgt / 3600, "today.h1", "today.hN") : P.t("today.target");
      const box = (ic, lbl, c) => `<div class="col ${c}"><div class="lbl">${P.ICON(ic)}${lbl}</div><div class="big">–:–</div><div class="sub">${P.t("today.startHint")}</div></div>`;
      const cols = box("flag", P.t("today.reach", { tl }), "gr") + box("door", P.t("today.leaveAt"), "am");
      c3.classList.remove("single");
      if (c3.innerHTML !== cols) c3.innerHTML = cols;
    }
    if (hasLeft) {
      const whole = tgt % 3600 === 0, tl = whole ? P.tn(tgt / 3600, "today.h1", "today.hN") : P.t("today.target"), pl = s.pause_left_s || 0, hm = P.fmt.hhmm;
      // decis (varianta C): două plăci egale, aliniate la stânga; pauza rămasă scrisă sub ora de plecare (fără pastilă / săgeată)
      const col = (ic, lbl, big, sub, c) => `<div class="col ${c || ""}"><div class="lbl">${P.ICON(ic)}${lbl}</div><div class="big">${big}</div><div class="sub">${sub || "&nbsp;"}</div></div>`;
      const restSub = P.t("today.restLeft", { t: fh(ceilMin(pl)) }), mid = "";
      let cols = "";
      if (s.work_left_s > 0) {
        const eight = hm(ceilMin(s.eight_at_s)), left = P.t("today.left", { t: fh(ceilMin(s.work_left_s)) });
        cols = pl > 0 && typeof s.est_s === "number"
          ? col("flag", P.t("today.reach", { tl }), eight, left, "gr") + mid + col("door", P.t("today.leaveAt"), hm(ceilMin(s.est_s)), restSub, "am")
          : col("flag", P.t("today.reachLeave", { tl }), eight, left, "gr one");
      } else {
        cols = pl > 0 && typeof s.est_s === "number"
          ? col("flag", P.t("today.all", { tl }), P.t("today.done"), "", "gr done") + mid + col("door", P.t("today.leaveAt"), hm(ceilMin(s.est_s)), restSub, "am")
          : col("flag", P.t("today.all", { tl }), P.t("today.done"), P.t("today.canLeave"), "gr one done");
      }
      const c3 = r("c3"), one = cols.includes(" one");
      c3.classList.toggle("single", one);
      if (c3.innerHTML !== cols) c3.innerHTML = cols;
      // „Program” = rând ca Lucrat / Pauză / Ai de recuperat (iconiță, etichetă, informația în dreapta)
      const pr = r("progRow"); pr.hidden = !s.schedule;
      if (s.schedule) {
        const sch = s.schedule.replace(/\s*[–-]\s*/, " – ");          // „08:25 – 16:55”, cu spații în jurul liniuței
        if (r("progSched").textContent !== sch) r("progSched").textContent = sch;
        const late = s.late_over ? P.t("today.late", { n: s.late_min }) : "";
        if (r("progLate").textContent !== late) r("progLate").textContent = late;
      }    }    const pd = r("progD"); pd.textContent = tgt > 0 ? "" : (s.day_off || P.t("today.dayoff"));
    // overtime: inelul rămâne plin (verde, cu strălucire lentă) + pastila „+0:23” lângă cronometru + „OVERTIME” mic în pastila de stare
    const overS = tgt > 0 ? Math.max(0, s.worked_s - tgt) : 0, over = overS >= 60;
    r("clock").className = "clock " + (over ? "over " : "") + (st === "REST" ? "REST" : pct >= 100 ? "done" : st === "none" ? "" : st);
    // în pauză inelul arată cât a rămas din pauza obligatorie (se golește lent); peste limită devine gol și roșu
    const breakLeft = st === "REST" && s.break_s > 0 && tgt > 0 ? Math.max(0, 1 - s.rested_s / s.break_s) : null;
    const ringPct = breakLeft !== null ? breakLeft * 100 : pct;
    r("clock").classList.toggle("rest-over", st === "REST" && s.break_s > 0 && s.rested_s > s.break_s);
    r("ring").style.strokeDashoffset = (590.6 * (1 - ringPct / 100)).toFixed(1);
    // starea în ceas; la overtime „+H:MM” (accent) după etichetă, cu secundele exacte în tooltip
    // timpul suplimentar pe al doilea rând, în același chenar (pe un rând lățea chenarul peste cifrele 10 și 2; decis 17.12)
    // etichetă lungă („În afara programului”): pe 2 rânduri, rupte cât mai egal, ca să rămână lizibilă între cifrele 10 și 2
    const words = String(s.label || "").split(" ");
    let l1 = words.join(" "), l2 = "";
    if (l1.length > 12 && words.length > 1) {
      let best = Infinity;
      for (let i = 1; i < words.length; i++) {
        const a = words.slice(0, i).join(" "), b = words.slice(i).join(" "), m = Math.max(a.length, b.length);
        if (m < best) { best = m; l1 = a; l2 = b; }
      }
    }
    const two = over || !!l2;
    const lb = r("statusText"), lbHtml = `<tspan x="100">${P.fmt.esc(l1)}</tspan>` + (l2 ? `<tspan x="100" dy="12">${P.fmt.esc(l2)}</tspan>` : "") +
      (over ? `<tspan class="ot" x="100" dy="12">+${P.fmt.esc(fh(overS))}<title>+${P.fmt.esc(P.fmt.fhs(overS))}</title></tspan>` : "");
    if (lb.innerHTML !== lbHtml) { lb.innerHTML = lbHtml; paint.lbFit = false; }
    if (!paint.lbFit) {
      // pe 2 rânduri: chenarul 55,5–84,5 = sub cifrele 11 / 1 (se termină la ~53) și deasupra datei (începe la 86)
      lb.classList.toggle("long", !!l2);
      paint.lbFit = fit(lb, r("lbR"), lb, two ? 70 : 68, two ? 29 : 21, 11.5);
      if (two) lb.setAttribute("y", 70 - 6);            // primul rând sus, al doilea (dy 12) dedesubt: perechea e centrată în chenar
    }
    const b = r("toggle"), cd = s.configured ? s.cooldown_s : 0;
    b.disabled = P.busy || cd > 0;
    // butonul rotund: pauză (⏸) cât lucrezi, ▶ în pauză / fără pontări; în cooldown arată numărătoarea inversă în locul etichetei
    const toPause = st === "WORK", ico = toPause ? PAUSE_SVG : PLAY_SVG;
    if (r("toggleI").dataset.k !== (toPause ? "p" : "w")) { r("toggleI").innerHTML = ico; r("toggleI").dataset.k = toPause ? "p" : "w"; }
    const rl = cd > 0 ? `${Math.floor(cd / 60)}:${String(cd % 60).padStart(2, "0")}` : P.t(toPause ? "today.shortPause" : "today.shortWork");   // decis: un cuvânt („Ia pauză” se citea „la pauză”)
    if (r("toggleM").textContent !== rl) r("toggleM").textContent = rl;
    b.classList.toggle("cd", cd > 0);
    sc.classList.toggle("can", !b.disabled);
    const full = !s.configured ? P.t("today.setup") : s.next_label;
    if (b.getAttribute("aria-label") !== full) b.setAttribute("aria-label", full);
    // a treia linie din cerc: doar în pauză, mm:ss din pauza obligatorie (roșu când e depășită); fraza întreagă în tooltip
    const mmss = x => `${Math.floor(x / 60)}:${String(x % 60).padStart(2, "0")}`;
    let sub = "", subTip = "", subNeg = false;
    if (s.configured && st === "REST") { const left = s.break_s - s.rested_s; subNeg = left <= 0; sub = mmss(Math.abs(left)); subTip = left > 0 ? P.t("today.breakLeft", { t: sub }) : P.t("today.breakOver", { t: sub }); }
    const rs = r("toggleS"); if (rs.textContent !== sub) rs.textContent = sub; rs.classList.toggle("neg", subNeg);
    const bt = cd > 0 ? P.t("today.cdTitle") : (subTip || full);
    if (b.title !== bt) b.title = bt;
    b.classList.toggle("toREST", st === "WORK"); b.classList.toggle("toWORK", st === "REST"); b.classList.toggle("alt", !s.configured);
  }

  async function onToggle() {
    if (P.live && !P.live.configured) { P.nav("settings/conexiune"); return; }
    P.busy = true; el.querySelector('[data-r="toggle"]').disabled = true;
    try {
      const r = await P.api().toggle();
      if (!r.ok) P.toast(r.error, 7000);
      else { if (r.note) P.toast(r.note, 7000); P.live = r.state; paint(r.state); P.changed(); }
    } finally { P.busy = false; await P.poll(); }
  }

  P.on("state", paint);
  P.router.register("home", {
    mount(root, sub, fresh) {
      if (!built) build(root);
      // intrare în cascadă (ceas, cronometru, rânduri, Program, panoul de jos, buton); nu la reîmprospătarea de 1 s
      if (fresh) P.enter(root.querySelectorAll(".clock, .sclock, .tright .row, .tfoot"));
    },
    unmount() {},
    reset() { built = false; if (el) el.innerHTML = ""; paint.live = undefined; paint.wk = undefined; paint.wkLen = undefined; paint.lbFit = false; },      // schimbarea limbii: se reconstruiește la următorul mount
  });
})();
