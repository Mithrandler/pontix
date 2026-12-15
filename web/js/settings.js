/* settings.js — ecranul „Setări": submeniu lateral cu 6 secțiuni (rute settings/<id>), un singur formular,
   buton Salvează lipit jos; + asistentul de la prima rulare (P.showSetup). */
(function () {
  "use strict";
  const $ = P.$, { hmToMin, minToHm } = P.fmt;
  const WK_L = ["L", "Ma", "Mi", "J", "V", "S", "D"];
  const SECS = [
    { id: "conexiune", icon: "link", label: "Conexiune" },
    { id: "program", icon: "clock", label: "Program" },
    { id: "inceput", icon: "flag", label: "Început calcul" },
    { id: "concediu", icon: "sun", label: "Concediu" },
    { id: "prior", icon: "history", label: "Ore dinainte de aplicație" },
    { id: "mementouri", icon: "bell", label: "Mementouri" },
    { id: "finalzi", icon: "moon", label: "Final de zi" },
    { id: "aplicatie", icon: "app", label: "Aplicație" },
  ];
  let built = false, loaded = false, carrySet = null, side = null, cur = "conexiune";

  /* ore de la început: 3 alegeri + (dacă ai ore) rândul „câte ore"; întoarce minute cu semn (− de recuperat, + în plus) */
  function carryCtl(box, opt = {}) {
    const labels = opt.labels || ["Nu am", "De recuperat", "În plus"], rows = opt.rows || ["", "", ""];
    box.className = "carry";
    box.innerHTML = `<div class="seg">${[0, -1, 1].map((s, i) => `<button type="button" data-s="${s}">${labels[i]}</button>`).join("")}</div>` +
      `<div class="carry-lbl muted"></div>` +
      `<div class="form"><input class="in-t num" data-r="h" inputmode="numeric" placeholder="ore"><span class="muted">h</span>` +
      `<input class="in-t num" data-r="m" inputmode="numeric" placeholder="min"><span class="muted">min</span></div>`;
    let sign = 0; const form = box.querySelector(".form"), lbl = box.querySelector(".carry-lbl"),
      h = box.querySelector("[data-r=h]"), m = box.querySelector("[data-r=m]");
    const idx = () => (sign === 0 ? 0 : sign < 0 ? 1 : 2);
    const paint = () => {
      box.querySelectorAll(".seg button").forEach(b => b.classList.toggle("on", +b.dataset.s === sign));
      form.style.display = sign ? "" : "none"; lbl.style.display = sign && rows[idx()] ? "" : "none"; lbl.textContent = rows[idx()];
    };
    box.querySelectorAll(".seg button").forEach(b => b.onclick = e => { e.preventDefault(); sign = +b.dataset.s; paint(); if (sign) h.focus(); });
    paint();
    return {
      sign: () => sign,
      get: () => sign ? sign * ((parseInt(h.value, 10) || 0) * 60 + (parseInt(m.value, 10) || 0)) : 0,
      set: min => { sign = Math.sign(min); h.value = Math.floor(Math.abs(min) / 60); m.value = Math.abs(min) % 60; paint(); },
    };
  }
  P.carryCtl = carryCtl;

  /* fără texte lungi pe ecran (ca să nu derulăm): explicațiile stau în iconița ⓘ, cu tooltip */
  const HEAD_ICON = { "Conexiune": "link", "Program": "clock", "Început calcul": "flag", "Concediu": "sun", "Ore dinainte de aplicație": "history", "Mementouri": "bell", "Final de zi": "moon", "Aplicație": "app" };
  const head = (t, d) => `<div class="sethead"><h2>${HEAD_ICON[t] ? `<span class="hic">${P.ICON(HEAD_ICON[t])}</span>` : ""}${t}${d ? P.infoIcon(d) : ""}</h2></div>`;
  const row = (lbl, hint, ctl, cls = "") => `<div class="srow ${cls}"><div class="lbl">${lbl}${hint ? P.infoIcon(hint) : ""}</div>${ctl}</div>`;
  const sw = id => `<input type="checkbox" id="${id}">`;

  function build(root) {
    root.innerHTML = `<div class="setlayout"><div class="setmain">
      <div class="setscroll">
        <section class="setpane" data-sec="conexiune">
          ${head("Conexiune", "Comanda curl primită de la firmă.")}
          <div class="banner" id="setBanner" hidden>Ca să poți ponta, lipește mai jos comanda curl a firmei tale și apasă Salvează.</div>
          <div class="sgroup">
            ${row("Nume angajat", "Se completează singur.", `<div class="ctl"><input class="in-t wide" id="sName" maxlength="80" placeholder="Prenume Nume" style="width:200px;text-align:left"></div>`)}
            <div class="sblock">
              <textarea class="in-t" id="curl" rows="3" spellcheck="false" placeholder="curl -X POST &quot;https://…&quot; -H &quot;…&quot;   (lasă gol ca să păstrezi conexiunea curentă)"></textarea>
              <div class="row-b"><button class="btn alt" id="analyze" type="button">Analizează</button><span class="msg" id="curlInfo"></span></div>
            </div>
            <div class="srow"><div class="lbl">Conexiunea curentă</div><span class="curcfg num" id="curCfg"></span></div>
          </div>
        </section>
        <section class="setpane" data-sec="program" hidden>
          ${head("Program")}
          <div class="sgroup">
            <div class="srow col"><div class="lbl">Ore pe zile${P.infoIcon("0 = zi liberă")}</div>
              <div class="wk-in" id="wkIn">${WK_L.map((l, i) => `<label>${l}<input class="in-t num" id="sWk${i}" inputmode="decimal"></label>`).join("")}</div></div>
            ${row("Începutul programului", "Peste 60 min întârziere apare „anunță!”.", `<div class="ctl"><input class="in-t num" id="sWorkStart" maxlength="5" placeholder="08:00"></div>`)}
            ${row("Pauză obligatorie pe zi", "Intră în program (8 h + 30 min = 08:00–16:30).", `<div class="ctl"><input class="in-t num" id="sBreak" inputmode="numeric"><span class="muted">min</span></div>`)}
          </div>
        </section>
        <section class="setpane" data-sec="inceput" hidden>
          ${head("Început calcul")}
          <div class="sgroup">
            ${row("Ore +/− se calculează de la", "Format AAAA-LL-ZZ; gol = prima zi pontată.", `<div class="ctl"><input class="in-t num wide" id="sStart" placeholder="2026-01-01"></div>`)}
            <div class="srow col"><div class="lbl">Ore de la început${P.infoIcon("Sold la data de început.")}</div><div id="sCarry"></div></div>
          </div>
        </section>
        <section class="setpane" data-sec="concediu" hidden>
          ${head("Concediu")}
          <div class="sgroup">
            ${row("Zile de concediu pe an", "", `<div class="ctl"><input class="in-t num" id="sVac" inputmode="decimal"></div>`)}
            ${row("Zile reportate din anul trecut", "", `<div class="ctl"><input class="in-t num" id="sVacCarry" inputmode="decimal"></div>`)}
            ${row("Zile deja luate înainte de aplicație", "Doar în anul curent.",`<div class="ctl"><input class="in-t num" id="sVacUsed" inputmode="numeric"></div>`)}
          </div>
        </section>
        <section class="setpane" data-sec="prior" hidden>
          ${head("Ore dinainte de aplicație", "Lunile fără pontaje aici: ore lucrate și țintă, până la o zi. Țintă goală = din calendar.")}
          <div class="sgroup"><div class="plist" id="priorList"></div></div>
          <div class="sgroup sblock">
            <div class="pform">
              <label>Luna<input class="in-t num" id="pMonth" placeholder="2026-11" maxlength="7"></label>
              <label>Până la (data)<input class="in-t num" id="pUntil" placeholder="2026-11-24" maxlength="10"></label>
              <label>Lucrat (h:mm)<input class="in-t num" id="pWorked" placeholder="130:33"></label>
              <label>Țintă (h:mm)<input class="in-t num" id="pTarget" placeholder="din calendar"></label>
              <div class="pfoot"><button class="btn" id="priorSave" type="button">Salvează luna</button><span class="msg" id="priorMsg"></span></div>
            </div>
          </div>
        </section>
        <section class="setpane" data-sec="mementouri" hidden>
          ${head("Mementouri")}
          <div class="sgroup">
            ${row("Nu ai pontat până la", "Dacă n-ai pontat până atunci.", `<div class="ctl"><input class="in-t num" id="sRsTime" maxlength="5" placeholder="09:30">${sw("sRsOn")}</div>`)}
            ${row("Încă pe WORKING după", "Dacă ai uitat să închei ziua.", `<div class="ctl"><input class="in-t num" id="sReTime" maxlength="5" placeholder="19:00">${sw("sReOn")}</div>`)}
            ${row("Pauză neluată după", "Dacă nu ți-ai luat pauza până atunci: „Mai ai X minute de pauză pe care nu ți-ai luat.”", `<div class="ctl"><input class="in-t num" id="sRbTime" maxlength="5" placeholder="13:00">${sw("sRbOn")}</div>`)}
          </div>
        </section>
        <section class="setpane" data-sec="finalzi" hidden>
          ${head("Final de zi")}
          <div class="sgroup">
            ${row("Ai făcut cele 8 ore", "Nu apare în weekend, sărbători sau concediu.", `<div class="ctl">${sw("sDoneOn")}</div>`)}
            ${row("Ore recuperate azi", "La fiecare oră recuperată și „Ești la zi!” la final.", `<div class="ctl">${sw("sOverOn")}</div>`)}
            ${row("Pauza la 7 ore", "La 7 ore fără pauza completă: „Mai ai X minute de pauză pe care nu ți-ai luat.”", `<div class="ctl">${sw("sBrkOn")}</div>`)}
            ${row("Mesaj de final de zi", "Bilanțul zilei și un salut, când pui pauză după 7:45 lucrate.", `<div class="ctl">${sw("sEodOn")}</div>`)}
          </div>
        </section>
        <section class="setpane" data-sec="aplicatie" hidden>
          ${head("Aplicație")}
          <div class="sgroup">
            ${row("Versiune", "", `<div class="ctl" style="flex:1;min-width:0;justify-content:flex-end"><span class="msg muted" id="updMsg" style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap"></span><span class="num" id="appVer"></span><button class="btn alt sm" id="updBtn" type="button">Verifică acum</button></div>`)}
            ${row("Verifică actualizări zilnic", "Descarcă singur versiunea nouă; se instalează la următoarea pornire.", `<div class="ctl">${sw("sUpd")}</div>`)}
            ${row("Pornește cu Windows", "Direct în tray, fără fereastră.", `<div class="ctl">${sw("sAuto")}</div>`)}
            ${row("Scurtătură de pontare", "Ctrl+Alt+Shift+P, apoi Da. Nu trimite nimic fără confirmare.", `<div class="ctl">${sw("sHot")}</div>`)}
    ${row("Popup când pauza depășește limita", "Fereastră în centrul ecranului.", `<div class="ctl">${sw("sPopup")}</div>`)}
            ${row("Reapare la fiecare", "", `<div class="ctl"><input class="in-t num" id="sRepeat" inputmode="numeric"><span class="muted">min</span></div>`)}
            ${row("Mod test", "Nu trimite nimic la server, doar local.", `<div class="ctl">${sw("sDry")}</div>`)}
          </div>
        </section>
      </div>
      <footer class="setfoot" id="setFoot"><button class="btn" id="saveSet" type="button">Salvează</button><span class="msg" id="setMsg"></span></footer>
    </div></div>`;
    side = P.ui.side(SECS, cur, id => P.nav("settings/" + id));
    root.querySelector(".setlayout").prepend(side.el);
    carrySet = carryCtl($("sCarry"));
    $("pUntil").onblur = async () => {
      const m = $("pMonth").value.trim(), u = $("pUntil").value.trim(); if (!m || !u) return;
      const r = await P.api().prior_suggest(m, u); if (r.ok) $("pTarget").placeholder = `${minToHm(r.target_min)} (din calendar)`;
    };
    $("priorSave").onclick = async () => {
      const e = $("priorMsg"), w = hmToMin($("pWorked").value), tg = $("pTarget").value.trim() ? hmToMin($("pTarget").value) : null;
      e.className = "msg neg"; e.textContent = "";
      if (isNaN(w) || (tg !== null && isNaN(tg))) { e.textContent = "Ore în formatul h:mm, de ex. 130:33."; return; }
      const r = await P.api().set_prior($("pMonth").value.trim(), $("pUntil").value.trim(), w, tg);
      if (!r.ok) { e.textContent = r.error; return; }
      ["pMonth", "pUntil", "pWorked", "pTarget"].forEach(i => $(i).value = "");
      await loadPrior(); P.changed(); P.toast("Ore dinainte de aplicație salvate.");
    };
    $("analyze").onclick = async () => {
      const r = await P.api().analyze_curl($("curl").value), e = $("curlInfo");
      e.className = "msg " + (r.ok ? "pos" : "neg");
      e.textContent = r.ok ? `Găsit: ${r.method} ${r.url_masked} · ${r.headers_n} header${r.headers_n === 1 ? "" : "e"}${r.has_body ? " · cu corp" : ""}` : r.error;
    };
    $("saveSet").onclick = save;
    $("updBtn").onclick = updClick;
    built = true;
  }

  /* actualizări: „Verifică acum" → „Actualizează acum (vX)" când e o versiune pregătită */
  let updStaged = null;
  function updPaint(u, msg) {
    updStaged = u && u.staged ? u.staged : null;
    const b = $("updBtn"), m = $("updMsg"), src = u && u.state === "doar_sursa" && !updStaged;
    b.textContent = updStaged ? `Actualizează acum (v${updStaged})` : "Verifică acum";
    b.classList.toggle("alt", !updStaged); b.disabled = !!src;
    m.className = "msg " + (u && u.state === "eroare" ? "neg" : "muted");
    m.textContent = updStaged ? "" : msg !== undefined ? msg : (src ? "Disponibil doar în aplicația instalată." : "");   // cu versiune pregătită, butonul spune tot
  }
  async function updLoad(s) {
    $("appVer").textContent = `${s.app_name || "Pontix"} ${s.version || ""}`.trim();
    updPaint(await P.api().update_status());
  }
  async function updClick() {
    const b = $("updBtn"); b.disabled = true;
    if (updStaged) {
      $("updMsg").textContent = "Se repornește…";
      const r = await P.api().update_apply_now();
      if (!r.ok) { b.disabled = false; $("updMsg").className = "msg neg"; $("updMsg").textContent = r.error || "Nu am putut actualiza."; }
      return;
    }
    $("updMsg").className = "msg muted"; $("updMsg").textContent = "Se verifică…";
    const u = await P.api().update_check_now();
    updPaint(u, u.message || ""); b.disabled = u.state === "doar_sursa" && !u.staged;
  }

  function show(id) {
    if (!SECS.some(s => s.id === id)) id = "conexiune";
    cur = id;
    document.querySelectorAll("#v-settings .setpane").forEach(p => p.hidden = p.dataset.sec !== id);
    side.set(id);
    $("setFoot").hidden = id === "prior";            // Ore dinainte de aplicație se salvează separat
    $("setMsg").textContent = "";
  }

  async function loadPrior() {
    const r = await P.api().prior_list(), box = $("priorList");
    box.innerHTML = (r.items || []).map(p => `<div class="pitem"><span class="pm num">${p.month}</span>
      <span class="pd num">până la ${p.until_label} · <b>${p.worked}</b> din ${p.target}</span>
      <span class="pa"><button class="btn alt sm" type="button" data-e="${p.month}">Modifică</button><button class="x" type="button" data-d="${p.month}" title="Șterge">✕</button></span></div>`).join("")
      || `<div class="srow"><span class="muted">Nicio lună adăugată.</span></div>`;
    box.querySelectorAll("[data-e]").forEach(b => b.onclick = () => {
      const p = r.items.find(x => x.month === b.dataset.e);
      $("pMonth").value = p.month; $("pUntil").value = p.until; $("pWorked").value = p.worked; $("pTarget").value = p.target;
      $("pWorked").focus();
    });
    box.querySelectorAll("[data-d]").forEach(b => b.onclick = async () => { await P.api().delete_prior(b.dataset.d); await loadPrior(); P.changed(); P.toast("Luna a fost ștearsă din orele dinainte de aplicație."); });
  }

  async function load() {
    const s = await P.api().settings();
    (s.week_target_h || [8, 8, 8, 8, 8, 0, 0]).forEach((h, i) => $("sWk" + i).value = h);
    loadPrior(); $("sBreak").value = s.break_min; carrySet.set(s.carry_in_min || 0); $("sWorkStart").value = s.work_start || ""; $("sName").value = s.employee_name || "";
    $("sRbOn").checked = !!s.remind_break_on; $("sRbTime").value = s.remind_break || "";
    $("sDoneOn").checked = s.remind_done_on !== false; $("sEodOn").checked = s.end_day_on !== false; $("sOverOn").checked = s.over_notify_on !== false; $("sBrkOn").checked = s.break_warn_on !== false;
    $("sStart").value = s.start_date; $("sRepeat").value = s.popup_repeat_min;
    $("sVac").value = s.vacation_days ?? ""; $("sVacCarry").value = s.vacation_carry ?? ""; $("sVacUsed").value = s.vacation_used_before ?? 0;
    $("sRsOn").checked = !!s.remind_start_on; $("sRsTime").value = s.remind_start || "";
    $("sReOn").checked = !!s.remind_end_on; $("sReTime").value = s.remind_end || "";
    $("sAuto").checked = s.autostart_real !== null && s.autostart_real !== undefined ? s.autostart_real : s.autostart;
    $("sPopup").checked = s.pause_popup; $("sHot").checked = s.hotkey_on !== false; $("sDry").checked = s.dry_run;
    $("sUpd").checked = s.update_check !== false; updLoad(s);
    $("sDry").disabled = s.forced_dry; if (s.forced_dry) $("sDry").checked = true;
    $("curCfg").textContent = s.has_url
      ? `${s.method} ${s.url_masked} · ${s.headers_n} header${s.headers_n === 1 ? "" : "e"}${s.has_body ? " · cu corp" : ""}`
      : "Nicio conexiune configurată încă.";
    $("setBanner").hidden = s.has_url || s.dry_run;
    $("curl").value = ""; $("curlInfo").textContent = ""; $("setMsg").textContent = "";
  }

  async function save() {
    const num = id => $(id).value.trim().replace(",", ".");
    const wk = WK_L.map((_, i) => { const v = num("sWk" + i); const f = parseFloat(v); return v !== "" && !isNaN(f) && /^[\d.]+$/.test(v) ? f : v; });
    const r = await P.api().save_settings({
      curl: $("curl").value, week_target_h: wk, break_min: num("sBreak"), carry_in_min: carrySet.get(),
      start_date: $("sStart").value.trim(), popup_repeat_min: num("sRepeat"),
      vacation_days: num("sVac"), vacation_carry: num("sVacCarry"), vacation_used_before: num("sVacUsed") || "0",
      remind_start_on: $("sRsOn").checked, remind_start: $("sRsTime").value.trim(),
      remind_end_on: $("sReOn").checked, remind_end: $("sReTime").value.trim(),
      employee_name: $("sName").value.trim(), work_start: $("sWorkStart").value.trim(), remind_break_on: $("sRbOn").checked, remind_break: $("sRbTime").value.trim(),
      remind_done_on: $("sDoneOn").checked, end_day_on: $("sEodOn").checked, over_notify_on: $("sOverOn").checked, break_warn_on: $("sBrkOn").checked,
      autostart: $("sAuto").checked, pause_popup: $("sPopup").checked, hotkey_on: $("sHot").checked, update_check: $("sUpd").checked, dry_run: $("sDry").checked });
    const e = $("setMsg"); e.className = "msg neg";
    if (!r.ok) { e.textContent = r.error; return; }
    e.textContent = ""; P.toast(r.warning || "Setări salvate.");     // confirmarea e doar toast-ul care dispare
    P.live = r.state; P.emit("state", r.state); await load(); P.changed();
  }

  P.router.register("settings", {
    mount(root, sub) {
      if (!built) build(root);
      show(sub || cur);
      if (!loaded) { loaded = true; load(); }
    },
    unmount() { loaded = false; },
  });

  /* ---------- prima rulare: 3 pași ---------- */
  P.showSetup = function () {
    const box = $("setup");
    box.innerHTML = `<div class="suCard">
      <div class="suProg"><i class="on"></i><i></i><i></i></div>
      <div class="suStep" id="su1"><div class="kick">Pasul 1 din 3</div><h2>Conectează-te la pontaj</h2>
        <div class="muted">Lipește comanda curl primită de la firmă.</div>
        <textarea class="in-t" id="suCurl" spellcheck="false" placeholder="curl -X POST &quot;https://…&quot; -H &quot;…&quot;"></textarea>
        <div class="msg neg" id="suMsg1"></div>
        <div class="su-actions"><button class="btn" id="su1Next" type="button">Continuă</button><button class="btn alt" id="su1Test" type="button">Încerc aplicația fără conectare (mod test)</button></div>
        <div class="suHint">În modul test nu se trimite nimic către server. Poți lipi curl-ul mai târziu, din Setări.</div></div>
      <div class="suStep" id="su2" hidden><div class="kick">Pasul 2 din 3</div><h2>Concediul tău</h2>
        <label class="suRow"><span>Câte zile de concediu ai pe an?</span><input class="in-t num" id="suVac" inputmode="numeric" value="21"></label>
        <label class="suRow"><span>Câte zile de concediu poți lua acum?</span><input class="in-t num" id="suLeft" inputmode="numeric" placeholder="ex. 5"></label>
        <div class="suHint">Cât îți spune HR că ai disponibil azi. Concediul se acumulează lunar. Lasă gol dacă n-ai luat nicio zi anul acesta.</div>
        <div class="suHint" id="suVacNote"></div><div class="msg neg" id="suMsg2"></div>
        <div class="su-actions"><button class="btn" id="su2Next" type="button">Continuă</button></div></div>
      <div class="suStep" id="su3" hidden><div class="kick">Pasul 3 din 3</div><h2>Cum stai cu orele la început?</h2>
        <div id="suCarry"></div>
        <div class="srow plain"><div class="lbl">Pornește Pontix odată cu Windows<small>Stă în tray, lângă ceas, fără fereastră. Se poate schimba din Setări › Aplicație.</small></div>
          <div class="ctl"><input type="checkbox" id="suAuto" checked></div></div>
        <div class="msg neg" id="suMsg3"></div>
        <div class="su-actions"><button class="btn" id="su3Next" type="button">Gata</button></div></div>
    </div>`;
    box.hidden = false;
    const carrySetup = carryCtl($("suCarry"), {
      labels: ["La zi, pornesc de la 0", "Am ore de recuperat", "Am ore în plus"],
      rows: ["", "Câte ore ai de recuperat?", "Câte ore ai în plus?"] });
    const suData = { test: false, vac: 21, left: 21 };
    const suShow = n => {
      [1, 2, 3].forEach(i => $("su" + i).hidden = i !== n);
      box.querySelectorAll(".suProg i").forEach((d, i) => d.classList.toggle("on", i < n));
    };
    $("su1Next").onclick = async () => {
      const v = $("suCurl").value.trim(), e = $("suMsg1"); e.textContent = ""; suData.test = false;
      if (!v) { if (P.live && P.live.configured) return suShow(2); e.textContent = "Lipește comanda curl sau alege modul test."; return; }
      const r = await P.api().analyze_curl(v);
      if (!r.ok) { e.textContent = r.error; return; }
      suShow(2);
    };
    $("su1Test").onclick = () => { suData.test = true; $("suCurl").value = ""; $("suMsg1").textContent = ""; suShow(2); };
    // acumulare lunară: azi ai acumulat drept × (zile trecute din an / zile în an); disponibile = acumulate − luate
    const accruedToday = vac => { const n = new Date(), y = n.getFullYear(), d0 = new Date(y, 0, 1), d1 = new Date(y + 1, 0, 1);
      return Math.round(vac * (Math.floor((n - d0) / 864e5) + 1) / Math.round((d1 - d0) / 864e5) * 10) / 10; };
    const note = () => {
      const vac = parseInt($("suVac").value, 10), raw = $("suLeft").value.trim(), left = parseInt(raw, 10), n = $("suVacNote");
      if (isNaN(vac)) { n.textContent = ""; return; }
      const acc = accruedToday(vac), f = P.fmt.fnum;
      n.textContent = raw === "" ? `→ azi ai acumulat ${f(acc)} zile din ${vac}, nicio zi luată`
        : isNaN(left) ? "" : left <= acc ? `→ ${f(acc)} acumulate azi − ${f(Math.round(acc - left))} luate deja = ${left} disponibile`
        : `→ ${left} disponibile (${f(Math.round(left - acc))} reportate din anul trecut)`;
    };
    $("suVac").oninput = note; $("suLeft").oninput = note;
    note();
    $("su2Next").onclick = () => {
      const vac = parseInt($("suVac").value.trim(), 10), raw = $("suLeft").value.trim(), left = parseInt(raw, 10), e = $("suMsg2"); e.textContent = "";
      if (isNaN(vac) || vac < 0 || vac > 60) { e.textContent = "Zilele pe an: un număr între 0 și 60."; return; }
      if (raw !== "" && (isNaN(left) || left < 0 || left > 120)) { e.textContent = "Zilele disponibile: un număr între 0 și 120 (sau lasă gol)."; return; }
      suData.vac = vac; suData.left = raw === "" ? null : left; suShow(3);
    };
    $("su3Next").onclick = async () => {
      const e = $("suMsg3"); e.textContent = "";
      if (carrySetup.sign() && !carrySetup.get()) { e.textContent = "Scrie câte ore (și minute, dacă sunt)."; return; }
      const r = await P.api().finish_setup($("suCurl").value, carrySetup.get(), suData.vac, suData.left, suData.test, $("suAuto").checked);
      if (r.ok && r.warning) P.toast(r.warning, 7000);
      if (!r.ok) { e.textContent = r.error; if (/curl/i.test(r.error)) { $("suMsg1").textContent = r.error; suShow(1); } return; }
      box.hidden = true; P.live = r.state; P.emit("state", r.state); P.changed();
      P.toast(suData.test ? "Gata. Mod test: nu se trimite nimic către server." : "Gata. Poți ponta.");
    };
    suShow(1);
  };
})();
