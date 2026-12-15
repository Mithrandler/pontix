/* today.js — ecranul „Azi": pastilă status, ceas analogic cu inel, cronometru, rânduri uniforme, buton de comutare. */
(function () {
  "use strict";
  const { fh } = P.fmt;
  let built = false, el = null;

  function build(root) {
    el = root;
    root.innerHTML = `
      <div class="td-grid">
        <div class="tleft">
          <div class="clock" data-r="clock">
            <svg viewBox="0 0 200 200" aria-hidden="true">
              <circle class="ring-bg" cx="100" cy="100" r="94"/>
              <circle class="ring" data-r="ring" cx="100" cy="100" r="94" transform="rotate(-90 100 100)"/>
              <circle class="face" cx="100" cy="100" r="83"/>
              <g data-r="ticks"></g>
              <g class="datewin"><rect x="134" y="86" width="28" height="28" rx="5"/><text class="dmo" data-r="dateMo" x="148" y="93.5"></text><text class="dday" data-r="dateDay" x="148" y="105.5"></text></g>
              <g data-r="hH"><path class="hd o" d="M97 108 L97 62 L100 50 L103 62 L103 108 Z"/><rect class="hd lume" x="98.6" y="64" width="2.8" height="28"/></g>
              <g data-r="hM"><path class="hd o" d="M97.5 108 L97.5 34 L100 24 L102.5 34 L102.5 108 Z"/><rect class="hd lume" x="99" y="36" width="2" height="52"/></g>
              <g data-r="hS"><line class="sec" x1="100" y1="120" x2="100" y2="36"/><circle class="pin2" cx="100" cy="30" r="5"/></g>
              <circle class="pin" cx="100" cy="100" r="4"/>
            </svg>
          </div>
          <div class="sclock" data-r="sclock"><div class="cl-plate"><div class="lab"><i></i><span data-r="statusText">…</span><span class="ot num" data-r="ot" hidden></span></div><span class="num cl-t" data-r="worked">00:00<small>:00</small></span></div></div>
        </div>
        <dl class="tright">
          
          <div class="row" style="--i:1"><dt><span class="ico">${P.ICON("check")}</span><span>Lucrat</span></dt><dd><b class="num" data-r="prog">0:00 / 8:00</b><small data-r="progD"></small></dd></div>
          <div class="row" style="--i:2"><dt><span class="ico">${P.ICON("cup")}</span><span>Pauză</span></dt><dd><b class="num" data-r="rest">0:00 / 0:30</b></dd></div>
          <div class="row" style="--i:3"><dt><span class="ico">${P.ICON("refresh")}</span><span data-r="totalLbl">…</span></dt><dd><b class="num" data-r="total">–</b><small class="num" data-r="totalD"></small></dd></div>
        <div class="row prog" data-r="progRow" hidden><dt><span class="ico">${P.ICON("clock")}</span><span>Program</span></dt><dd><b class="num" data-r="progSched"></b><small class="neg" data-r="progLate"></small></dd></div>
        <div class="tfoot" data-r="leftRow" hidden><div class="c3" data-r="c3"></div></div>
        </dl>
      </div>
      <div class="homeBottom"><button data-r="toggle" class="toggle" disabled><span class="m" data-r="toggleM">Comută</span><span class="sub" data-r="toggleS"></span></button></div>`;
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
    const MONTHS = ["IAN", "FEB", "MAR", "APR", "MAI", "IUN", "IUL", "AUG", "SEP", "OCT", "NOI", "DEC"];
    let dateKey = "";
    const tick = () => {
      const n = new Date(), dk = n.getDate() + "-" + n.getMonth();
      if (dk !== dateKey) { dateKey = dk; r("dateMo").textContent = MONTHS[n.getMonth()]; r("dateDay").textContent = n.getDate(); }
      const s = n.getSeconds() + n.getMilliseconds() / 1000, m = n.getMinutes() + s / 60, h = (n.getHours() % 12) + m / 60;
      rot("hS", s * 6); rot("hM", m * 6); rot("hH", h * 30);
    };
    tick(); setInterval(tick, 50);
    r("toggle").onclick = onToggle;
    built = true;
    if (P.live) paint(P.live);
  }

  function paint(s) {
    if (!built) return;
    const r = k => el.querySelector(`[data-r="${k}"]`);
    const st = s.status || "none";
    // starea (în placa cronometrului): culoarea urmează starea; la schimbare, cifrele și placa „se aprind” scurt
    const sc = r("sclock");
    if (sc.dataset.st !== undefined && sc.dataset.st !== st) { sc.classList.remove("glow"); void sc.offsetWidth; sc.classList.add("glow"); }
    sc.dataset.st = st;
    const lblTxt = s.label + (st === "WORK" && (s.today_over_min || 0) >= 1 ? " OVERTIME" : "");
    if (r("statusText").textContent !== lblTxt) r("statusText").textContent = lblTxt;
    // cifre fine: ore:minute mari, secundele estompate
    // fiecare cifră într-un span cu lățime fixă → placa nu își schimbă dimensiunea când se schimbă cifrele
    const fx = (t) => P.fmt.esc(t).replace(/[0-9:]/g, (c) => `<i class="${c === ":" ? "c" : "d"}">${c}</i>`);
    const wk = String(s.worked), cut = wk.lastIndexOf(":"), wkHtml = cut > 0 ? `${fx(wk.slice(0, cut))}<small>${fx(wk.slice(cut))}</small>` : fx(wk);
    if (r("worked").innerHTML !== wkHtml) r("worked").innerHTML = wkHtml;
    const rest = r("rest"); rest.textContent = `${s.rested.slice(0, 5).replace(/^0/, "")} / ${fh(s.break_s)}`; rest.className = "num " + (s.rest_over ? "neg" : "");
    // totalul „live”: până ieri + overtime-ul de azi (ziua în curs nu se scade cât e sub 8 h)
    const live = typeof s.total_live_min === "number" ? s.total_live_min : s.total_prev_min;
    const bal = P.roBal(live), tt = r("total");
    const od = P.overTodayHtml(s.today_over_min || 0, s.total_prev_min), tdEl = r("totalD");
    if (tdEl.innerHTML !== od) tdEl.innerHTML = od;
    // culoarea (roșu de recuperat / verde în plus / alb la zi) se pune direct; evidențierea doar când valoarea chiar se schimbă
    // culoare stabilă (fără evidențiere la fiecare minut); pulsul doar când totalul ajunge la o oră FIXĂ (5 ore, 4 ore…) sau la 0
    tt.className = "num " + bal.cls + (tt.classList.contains("pulse") ? " pulse" : "");
    const balHtml = bal.val.replace(" și ", " și<br>");           // „4 ore și / 35 de minute”, unul sub altul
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
    lr.hidden = !hasLeft; if (!hasLeft) r("progRow").hidden = true;
    if (hasLeft) {
      const whole = tgt % 3600 === 0, tl = whole ? `${tgt / 3600} ${tgt / 3600 === 1 ? "oră" : "ore"}` : "ținta", pl = s.pause_left_s || 0, hm = P.fmt.hhmm;
      const col = (ic, lbl, big, sub, c) => `<div class="col ${c || ""}"><div class="lbl">${P.ICON(ic)}${lbl}</div><div class="big">${big}</div><div class="sub">${sub || "&nbsp;"}</div></div>`;
      const mid = `<div class="mid"><span class="chip">+ pauză ${fh(ceilMin(pl))}</span>${P.ICON("arrow")}</div>`;
      let cols = "";
      if (s.work_left_s > 0) {
        const eight = hm(ceilMin(s.eight_at_s)), left = `mai ai <b>${fh(ceilMin(s.work_left_s))}</b>`;
        cols = pl > 0 && typeof s.est_s === "number"
          ? col("flag", `Faci ${tl} la`, eight, left, "gr") + mid + col("door", "Poți pleca la", hm(ceilMin(s.est_s)), "", "am")
          : col("flag", `Faci ${tl} și pleci la`, eight, left, "gr one");
      } else {
        cols = pl > 0 && typeof s.est_s === "number"
          ? col("flag", `Cele ${tl}`, "Făcute ✓", "", "gr done") + mid + col("door", "Poți pleca la", hm(ceilMin(s.est_s)), "", "am")
          : col("flag", `Cele ${tl}`, "Făcute ✓", "poți pleca", "gr one done");
      }
      const c3 = r("c3"), one = cols.includes(" one");
      c3.classList.toggle("single", one);
      if (c3.innerHTML !== cols) c3.innerHTML = cols;
      // „Program” = rând ca Lucrat / Pauză / Ai de recuperat (iconiță, etichetă, informația în dreapta)
      const pr = r("progRow"); pr.hidden = !s.schedule;
      if (s.schedule) {
        if (r("progSched").textContent !== s.schedule) r("progSched").textContent = s.schedule;
        const late = s.late_over ? `întârziere ${s.late_min} min — anunță!` : "";
        if (r("progLate").textContent !== late) r("progLate").textContent = late;
      }    }    const pd = r("progD"); pd.textContent = tgt > 0 ? "" : (s.day_off || "Zi liberă");
    // overtime: inelul rămâne plin (verde, cu strălucire lentă) + pastila „+0:23” lângă cronometru + „OVERTIME” mic în pastila de stare
    const overS = tgt > 0 ? Math.max(0, s.worked_s - tgt) : 0, over = overS >= 60;
    r("clock").className = "clock " + (over ? "over " : "") + (st === "REST" ? "REST" : pct >= 100 ? "done" : st === "none" ? "" : st);
    // în pauză inelul arată cât a rămas din pauza obligatorie (se golește lent); peste limită devine gol și roșu
    const breakLeft = st === "REST" && s.break_s > 0 && tgt > 0 ? Math.max(0, 1 - s.rested_s / s.break_s) : null;
    const ringPct = breakLeft !== null ? breakLeft * 100 : pct;
    r("clock").classList.toggle("rest-over", st === "REST" && s.break_s > 0 && s.rested_s > s.break_s);
    r("ring").style.strokeDashoffset = (590.6 * (1 - ringPct / 100)).toFixed(1);
    const ot = r("ot"); ot.hidden = !over; if (over) { ot.textContent = "+" + fh(overS); ot.dataset.tip = "+" + P.fmt.fhs(overS); }
    const b = r("toggle"), cd = s.configured ? s.cooldown_s : 0;
    b.disabled = P.busy || cd > 0;
    r("toggleM").textContent = !s.configured ? "Configurează conexiunea"
      : cd > 0 ? `${s.next_label} · ${Math.floor(cd / 60)}:${String(cd % 60).padStart(2, "0")}` : s.next_label;
    // a doua linie a butonului: doar în pauză, cât a mai rămas din pauza obligatorie
    const mmss = x => `${Math.floor(x / 60)}:${String(x % 60).padStart(2, "0")}`;
    let sub = "";
    if (s.configured && st === "REST") { const left = s.break_s - s.rested_s; sub = left > 0 ? `pauză: mai ai ${mmss(left)}` : `pauză depășită cu ${mmss(-left)}`; }
    if (r("toggleS").textContent !== sub) r("toggleS").textContent = sub;
    b.title = cd > 0 ? "Minim 2 minute între pontări." : "";
    b.className = "toggle " + (!s.configured ? "alt" : s.status === "WORK" ? "toREST live" : "");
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
    mount(root) { if (!built) build(root); },
    unmount() {},
  });
})();
