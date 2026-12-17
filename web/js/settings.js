/* settings.js — ecranul „Setări": submeniu lateral cu 6 secțiuni (rute settings/<id>), un singur formular,
   buton Salvează lipit jos; + asistentul de la prima rulare (P.showSetup). */
(function () {
  "use strict";
  const $ = P.$, { hmToMin, minToHm } = P.fmt;
  const WK_L = () => P.t("wd.set");
  const SEC_ICON = { conexiune: "link", program: "clock", inceput: "flag", concediu: "sun", prior: "history", mementouri: "bell", finalzi: "moon", aplicatie: "app" };
  const SECS = () => Object.keys(SEC_ICON).map(id => ({ id, icon: SEC_ICON[id], label: P.t("set.sec." + id) }));
  const hdrTxt = (n, hdrs) => `${n} ${P.t(n === 1 ? "set.header1" : "set.headerN")}`;
  let built = false, loaded = false, carrySet = null, side = null, cur = "conexiune";

  /* ore de la început: 3 alegeri + (dacă ai ore) rândul „câte ore"; întoarce minute cu semn (− de recuperat, + în plus) */
  function carryCtl(box, opt = {}) {
    const labels = opt.labels || [P.t("carry.none"), P.t("carry.neg"), P.t("carry.pos")], rows = opt.rows || ["", "", ""];
    box.className = "carry";
    box.innerHTML = `<div class="seg">${[0, -1, 1].map((s, i) => `<button type="button" data-s="${s}">${labels[i]}</button>`).join("")}</div>` +
      `<div class="carry-lbl muted"></div>` +
      `<div class="form"><input class="in-t num" data-r="h" inputmode="numeric" placeholder="${P.t("carry.hPh")}"><span class="muted">${P.t("carry.h")}</span>` +
      `<input class="in-t num" data-r="m" inputmode="numeric" placeholder="${P.t("carry.mPh")}"><span class="muted">${P.t("carry.min")}</span></div>`;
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
  const head = (id, d) => `<div class="sethead"><h2><span class="hic">${P.ICON(SEC_ICON[id])}</span>${P.t("set.sec." + id)}${d ? P.infoIcon(P.t(d)) : ""}</h2></div>`;
  const row = (lbl, hint, ctl, cls = "") => `<div class="srow ${cls}"><div class="lbl">${P.t(lbl)}${hint ? P.infoIcon(P.t(hint)) : ""}</div>${ctl}</div>`;
  const sw = id => `<input type="checkbox" id="${id}">`;

  function build(root) {
    root.innerHTML = `<div class="setlayout"><div class="setmain">
      <div class="setscroll">
        <section class="setpane" data-sec="conexiune">
          ${head("conexiune", "set.conn.info")}
          <div class="banner" id="setBanner" hidden>${P.t("set.conn.banner")}</div>
          <div class="sgroup">
            ${row("set.name", "set.name.hint", `<div class="ctl"><input class="in-t wide" id="sName" maxlength="80" placeholder="${P.t("set.name.ph")}" style="width:200px;text-align:left"></div>`)}
            <div class="sblock">
              <textarea class="in-t" id="curl" rows="3" spellcheck="false" placeholder="${P.fmt.esc(P.t("set.curl.ph"))}"></textarea>
              <div class="row-b"><button class="btn alt" id="analyze" type="button">${P.t("set.analyze")}</button><span class="msg" id="curlInfo"></span></div>
            </div>
            <div class="srow"><div class="lbl">${P.t("set.curCfg")}</div><span class="curcfg num" id="curCfg"></span></div>
          </div>
        </section>
        <section class="setpane" data-sec="program" hidden>
          ${head("program")}
          <div class="sgroup">
            <div class="srow col"><div class="lbl">${P.t("set.hours")}${P.infoIcon(P.t("set.hours.hint"))}</div>
              <div class="wk-in" id="wkIn">${WK_L().map((l, i) => `<label>${l}<input class="in-t num" id="sWk${i}" inputmode="decimal"></label>`).join("")}</div></div>
            ${row("set.workStart", "set.workStart.hint", `<div class="ctl"><input class="in-t num" id="sWorkStart" maxlength="5" placeholder="08:00"></div>`)}
            ${row("set.break", "set.break.hint", `<div class="ctl"><input class="in-t num" id="sBreak" inputmode="numeric"><span class="muted">${P.t("set.min")}</span></div>`)}
          </div>
        </section>
        <section class="setpane" data-sec="inceput" hidden>
          ${head("inceput")}
          <div class="sgroup">
            ${row("set.start", "set.start.hint", `<div class="ctl"><input class="in-t num wide" id="sStart" placeholder="2026-01-01"></div>`)}
            <div class="srow col"><div class="lbl">${P.t("set.carry")}${P.infoIcon(P.t("set.carry.hint"))}</div><div id="sCarry"></div></div>
          </div>
        </section>
        <section class="setpane" data-sec="concediu" hidden>
          ${head("concediu")}
          <div class="sgroup">
            ${row("set.vac", "", `<div class="ctl"><input class="in-t num" id="sVac" inputmode="decimal"></div>`)}
            ${row("set.vacCarry", "", `<div class="ctl"><input class="in-t num" id="sVacCarry" inputmode="decimal"></div>`)}
            ${row("set.vacUsed", "set.vacUsed.hint",`<div class="ctl"><input class="in-t num" id="sVacUsed" inputmode="numeric"></div>`)}
          </div>
        </section>
        <section class="setpane" data-sec="prior" hidden>
          ${head("prior", "set.prior.info")}
          <div class="sgroup"><div class="plist" id="priorList"></div></div>
          <div class="sgroup sblock">
            <div class="pform">
              <label>${P.t("set.prior.month")}<input class="in-t num" id="pMonth" placeholder="2026-11" maxlength="7"></label>
              <label>${P.t("set.prior.until")}<input class="in-t num" id="pUntil" placeholder="2026-11-24" maxlength="10"></label>
              <label>${P.t("set.prior.worked")}<input class="in-t num" id="pWorked" placeholder="130:33"></label>
              <label>${P.t("set.prior.target")}<input class="in-t num" id="pTarget" placeholder="${P.t("set.prior.targetPh")}"></label>
              <div class="pfoot"><button class="btn" id="priorSave" type="button">${P.t("set.prior.save")}</button><span class="msg" id="priorMsg"></span></div>
            </div>
          </div>
        </section>
        <section class="setpane" data-sec="mementouri" hidden>
          ${head("mementouri")}
          <div class="sgroup">
            ${row("set.ntf", "set.ntf.hint", `<div class="ctl"><div class="seg" id="sNtf">${["pontix", "windows", "off"].map(k => `<button type="button" data-n="${k}">${P.t("set.ntf." + k)}</button>`).join("")}</div></div>`)}
            ${row("set.rs", "set.rs.hint", `<div class="ctl"><input class="in-t num" id="sRsTime" maxlength="5" placeholder="09:30">${sw("sRsOn")}</div>`)}
            ${row("set.re", "set.re.hint", `<div class="ctl"><input class="in-t num" id="sReTime" maxlength="5" placeholder="19:00">${sw("sReOn")}</div>`)}
            ${row("set.rb", "set.rb.hint", `<div class="ctl"><input class="in-t num" id="sRbTime" maxlength="5" placeholder="13:00">${sw("sRbOn")}</div>`)}
          </div>
        </section>
        <section class="setpane" data-sec="finalzi" hidden>
          ${head("finalzi")}
          <div class="sgroup">
            ${row("set.done", "set.done.hint", `<div class="ctl">${sw("sDoneOn")}</div>`)}
            ${row("set.over", "set.over.hint", `<div class="ctl">${sw("sOverOn")}</div>`)}
            ${row("set.brk7", "set.brk7.hint", `<div class="ctl">${sw("sBrkOn")}</div>`)}
            ${row("set.eod", "set.eod.hint", `<div class="ctl">${sw("sEodOn")}</div>`)}
          </div>
        </section>
        <section class="setpane" data-sec="aplicatie" hidden>
          ${head("aplicatie")}
          <div class="sgroup">
            ${row("set.version", "", `<div class="ctl" style="flex:1;min-width:0;justify-content:flex-end"><span class="msg muted" id="updMsg" style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap"></span><span class="num" id="appVer"></span><button class="btn alt sm" id="updBtn" type="button">${P.t("set.checkNow")}</button></div>`)}
            ${row("set.updDaily", "set.updDaily.hint", `<div class="ctl">${sw("sUpd")}</div>`)}
            ${row("set.frames", "set.frames.hint", `<div class="ctl">${sw("sFrames")}</div>`)}
            ${row("set.autostart", "set.autostart.hint", `<div class="ctl">${sw("sAuto")}</div>`)}
            ${row("set.hotkey", "set.hotkey.hint", `<div class="ctl">${sw("sHot")}</div>`)}
    ${row("set.popup", "set.popup.hint", `<div class="ctl">${sw("sPopup")}</div>`)}
            ${row("set.repeat", "", `<div class="ctl"><input class="in-t num" id="sRepeat" inputmode="numeric"><span class="muted">${P.t("set.min")}</span></div>`)}
            ${row("set.dry", "set.dry.hint", `<div class="ctl">${sw("sDry")}</div>`)}
          </div>
        </section>
      </div>
      <footer class="setfoot" id="setFoot"><button class="btn" id="saveSet" type="button">${P.t("set.saveBtn")}</button><span class="msg" id="setMsg"></span></footer>
    </div></div>`;
    side = P.ui.side(SECS(), cur, id => P.nav("settings/" + id));
    root.querySelector(".setlayout").prepend(side.el);
    carrySet = carryCtl($("sCarry"));
    $("sNtf").querySelectorAll("button").forEach(b => b.onclick = () => ntfSet(b.dataset.n));
    $("pUntil").onblur = async () => {
      const m = $("pMonth").value.trim(), u = $("pUntil").value.trim(); if (!m || !u) return;
      const r = await P.api().prior_suggest(m, u); if (r.ok) $("pTarget").placeholder = `${minToHm(r.target_min)} (din calendar)`;
    };
    $("priorSave").onclick = async () => {
      const e = $("priorMsg"), w = hmToMin($("pWorked").value), tg = $("pTarget").value.trim() ? hmToMin($("pTarget").value) : null;
      e.className = "msg neg"; e.textContent = "";
      if (isNaN(w) || (tg !== null && isNaN(tg))) { e.textContent = P.t("set.prior.fmt"); return; }
      const r = await P.api().set_prior($("pMonth").value.trim(), $("pUntil").value.trim(), w, tg);
      if (!r.ok) { e.textContent = r.error; return; }
      ["pMonth", "pUntil", "pWorked", "pTarget"].forEach(i => $(i).value = "");
      await loadPrior(); P.changed(); P.toast(P.t("set.prior.saved"));
    };
    $("analyze").onclick = async () => {
      const r = await P.api().analyze_curl($("curl").value), e = $("curlInfo");
      e.className = "msg " + (r.ok ? "pos" : "neg");
      e.textContent = r.ok ? P.t("set.found", { method: r.method, url: r.url_masked, h: r.headers_n, headers: P.t(r.headers_n === 1 ? "set.header1" : "set.headerN"), body: r.has_body ? P.t("set.withBody") : "" }) : r.error;
    };
    $("saveSet").onclick = save;
    $("updBtn").onclick = updClick;
    built = true;
  }

  /* actualizări: „Verifică acum" → „Actualizează acum (vX)" când e o versiune pregătită */
  let updStaged = null;
  function updPaint(u, msg) {
    updStaged = u && u.staged ? u.staged : null;
    P.updBadge(u);
    const b = $("updBtn"), m = $("updMsg"), src = u && u.state === "doar_sursa" && !updStaged;
    b.textContent = updStaged ? P.t("set.updateNow", { v: updStaged }) : P.t("set.checkNow");
    b.classList.toggle("alt", !updStaged); b.disabled = !!src;
    m.className = "msg " + (u && u.state === "eroare" ? "neg" : "muted");
    m.textContent = updStaged ? "" : msg !== undefined ? msg : (src ? P.t("set.onlyInstalled") : "");   // cu versiune pregătită, butonul spune tot
  }
  async function updLoad(s) {
    $("appVer").textContent = `${s.app_name || "Pontix"} ${s.version || ""}`.trim();
    updPaint(await P.api().update_status());
  }
  async function updClick() {
    const b = $("updBtn"); b.disabled = true;
    if (updStaged) {
      $("updMsg").textContent = P.t("set.restarting");
      const r = await P.api().update_apply_now();
      if (!r.ok) { b.disabled = false; $("updMsg").className = "msg neg"; $("updMsg").textContent = r.error || P.t("set.updFail"); }
      return;
    }
    $("updMsg").className = "msg muted"; $("updMsg").textContent = P.t("set.checking");
    const u = await P.api().update_check_now();
    updPaint(u, u.message || ""); b.disabled = u.state === "doar_sursa" && !u.staged;
  }

  function show(id) {
    if (!SEC_ICON[id]) id = "conexiune";
    cur = id;
    document.querySelectorAll("#v-settings .setpane").forEach(p => p.hidden = p.dataset.sec !== id);
    side.set(id);
    $("setFoot").hidden = id === "prior";            // Ore dinainte de aplicație se salvează separat
    $("setMsg").textContent = "";
  }

  async function loadPrior() {
    const r = await P.api().prior_list(), box = $("priorList");
    box.innerHTML = (r.items || []).map(p => `<div class="pitem"><span class="pm num">${p.month}</span>
      <span class="pd num">${P.t("set.prior.until2", { d: p.until_label, w: p.worked, t: p.target })}</span>
      <span class="pa"><button class="btn alt sm" type="button" data-e="${p.month}">${P.t("set.prior.edit")}</button><button class="x" type="button" data-d="${p.month}" title="${P.fmt.esc(P.t("ui.delete"))}">✕</button></span></div>`).join("")
      || `<div class="srow"><span class="muted">${P.t("set.prior.none")}</span></div>`;
    box.querySelectorAll("[data-e]").forEach(b => b.onclick = () => {
      const p = r.items.find(x => x.month === b.dataset.e);
      $("pMonth").value = p.month; $("pUntil").value = p.until; $("pWorked").value = p.worked; $("pTarget").value = p.target;
      $("pWorked").focus();
    });
    box.querySelectorAll("[data-d]").forEach(b => b.onclick = async () => { await P.api().delete_prior(b.dataset.d); await loadPrior(); P.changed(); P.toast(P.t("set.prior.deleted")); });
  }

  /* notificări: exact una dintre Pontix / Windows / Oprit */
  let ntf = "pontix";
  function ntfSet(k) { ntf = k; $("sNtf").querySelectorAll("button").forEach(b => b.classList.toggle("on", b.dataset.n === k)); }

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
    $("sUpd").checked = s.update_check !== false; $("sFrames").checked = s.frames !== false; ntfSet(s.notify_style || "pontix"); updLoad(s);
    $("sDry").disabled = s.forced_dry; if (s.forced_dry) $("sDry").checked = true;
    $("curCfg").textContent = s.has_url
      ? `${s.method} ${s.url_masked} · ${hdrTxt(s.headers_n)}${s.has_body ? P.t("set.withBody") : ""}`
      : P.t("set.noConn");
    $("setBanner").hidden = s.has_url || s.dry_run;
    $("curl").value = ""; $("curlInfo").textContent = ""; $("setMsg").textContent = "";
  }

  async function save() {
    const num = id => $(id).value.trim().replace(",", ".");
    const wk = WK_L().map((_, i) => { const v = num("sWk" + i); const f = parseFloat(v); return v !== "" && !isNaN(f) && /^[\d.]+$/.test(v) ? f : v; });
    const r = await P.api().save_settings({
      curl: $("curl").value, week_target_h: wk, break_min: num("sBreak"), carry_in_min: carrySet.get(),
      start_date: $("sStart").value.trim(), popup_repeat_min: num("sRepeat"),
      vacation_days: num("sVac"), vacation_carry: num("sVacCarry"), vacation_used_before: num("sVacUsed") || "0",
      remind_start_on: $("sRsOn").checked, remind_start: $("sRsTime").value.trim(),
      remind_end_on: $("sReOn").checked, remind_end: $("sReTime").value.trim(),
      employee_name: $("sName").value.trim(), work_start: $("sWorkStart").value.trim(), remind_break_on: $("sRbOn").checked, remind_break: $("sRbTime").value.trim(),
      remind_done_on: $("sDoneOn").checked, end_day_on: $("sEodOn").checked, over_notify_on: $("sOverOn").checked, break_warn_on: $("sBrkOn").checked,
      autostart: $("sAuto").checked, pause_popup: $("sPopup").checked, hotkey_on: $("sHot").checked, update_check: $("sUpd").checked, frames: $("sFrames").checked, notify_style: ntf, dry_run: $("sDry").checked });
    const e = $("setMsg"); e.className = "msg neg";
    if (!r.ok) { e.textContent = r.error; return; }
    e.textContent = ""; P.toast(r.warning || P.t("set.saved"));     // confirmarea e doar toast-ul care dispare
    P.live = r.state; P.emit("state", r.state); await load(); P.changed();
  }

  P.router.register("settings", {
    mount(root, sub, fresh) {
      if (!built) build(root);
      show(sub || cur);
      // intrare în cascadă: meniul lateral (doar la deschiderea ecranului), apoi blocurile secțiunii și bara de jos
      if (fresh) {
        const pane = root.querySelector(`.setpane[data-sec="${cur}"]`);
        P.enter([...(fresh === "enter" ? root.querySelectorAll(".setlayout > .side") : []), ...pane.children, $("setFoot")]);
      }
      if (!loaded) { loaded = true; load(); }
    },
    unmount() { loaded = false; },
    reset() { built = false; loaded = false; if ($("v-settings")) $("v-settings").innerHTML = ""; },
  });

  /* ---------- prima rulare: 3 pași ---------- */
  P.showSetup = function () {
    const box = $("setup");
    box.innerHTML = `<div class="suCard">
      <div class="suProg"><i class="on"></i><i></i><i></i></div>
      <div class="suStep" id="su1"><div class="kick">${P.t("su.step", { n: 1 })}</div><h2>${P.t("su.1.title")}</h2>
        <div class="muted">${P.t("su.1.sub")}</div>
        <textarea class="in-t" id="suCurl" spellcheck="false" placeholder="curl -X POST &quot;https://…&quot; -H &quot;…&quot;"></textarea>
        <div class="msg neg" id="suMsg1"></div>
        <div class="su-actions"><button class="btn" id="su1Next" type="button">${P.t("su.1.continue")}</button><button class="btn alt" id="su1Test" type="button">${P.t("su.1.test")}</button></div>
        <div class="suHint">${P.t("su.1.hint")}</div></div>
      <div class="suStep" id="su2" hidden><div class="kick">${P.t("su.step", { n: 2 })}</div><h2>${P.t("su.2.title")}</h2>
        <label class="suRow"><span>${P.t("su.2.perYear")}</span><input class="in-t num" id="suVac" inputmode="numeric" value="21"></label>
        <label class="suRow"><span>${P.t("su.2.now")}</span><input class="in-t num" id="suLeft" inputmode="numeric" placeholder="${P.t("su.2.nowPh")}"></label>
        <div class="suHint">${P.t("su.2.hint")}</div>
        <div class="suHint" id="suVacNote"></div><div class="msg neg" id="suMsg2"></div>
        <div class="su-actions"><button class="btn" id="su2Next" type="button">${P.t("su.1.continue")}</button></div></div>
      <div class="suStep" id="su3" hidden><div class="kick">${P.t("su.step", { n: 3 })}</div><h2>${P.t("su.3.title")}</h2>
        <div id="suCarry"></div>
        <div class="srow plain"><div class="lbl">${P.t("su.3.auto")}<small>${P.t("su.3.autoHint")}</small></div>
          <div class="ctl"><input type="checkbox" id="suAuto" checked></div></div>
        <div class="msg neg" id="suMsg3"></div>
        <div class="su-actions"><button class="btn" id="su3Next" type="button">${P.t("su.3.go")}</button></div></div>
    </div>`;
    box.hidden = false;
    const carrySetup = carryCtl($("suCarry"), {
      labels: [P.t("su.carry.none"), P.t("su.carry.neg"), P.t("su.carry.pos")],
      rows: ["", P.t("su.carry.rowNeg"), P.t("su.carry.rowPos")] });
    const suData = { test: false, vac: 21, left: 21 };
    const suShow = n => {
      [1, 2, 3].forEach(i => $("su" + i).hidden = i !== n);
      box.querySelectorAll(".suProg i").forEach((d, i) => d.classList.toggle("on", i < n));
    };
    $("su1Next").onclick = async () => {
      const v = $("suCurl").value.trim(), e = $("suMsg1"); e.textContent = ""; suData.test = false;
      if (!v) { if (P.live && P.live.configured) return suShow(2); e.textContent = P.t("su.1.err"); return; }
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
      n.textContent = raw === "" ? P.t("su.2.note0", { a: f(acc), v: vac })
        : isNaN(left) ? "" : left <= acc ? P.t("su.2.note1", { a: f(acc), u: f(Math.round(acc - left)), l: left })
        : P.t("su.2.note2", { l: left, c: f(Math.round(left - acc)) });
    };
    $("suVac").oninput = note; $("suLeft").oninput = note;
    note();
    $("su2Next").onclick = () => {
      const vac = parseInt($("suVac").value.trim(), 10), raw = $("suLeft").value.trim(), left = parseInt(raw, 10), e = $("suMsg2"); e.textContent = "";
      if (isNaN(vac) || vac < 0 || vac > 60) { e.textContent = P.t("su.2.errYear"); return; }
      if (raw !== "" && (isNaN(left) || left < 0 || left > 120)) { e.textContent = P.t("su.2.errLeft"); return; }
      suData.vac = vac; suData.left = raw === "" ? null : left; suShow(3);
    };
    $("su3Next").onclick = async () => {
      const e = $("suMsg3"); e.textContent = "";
      if (carrySetup.sign() && !carrySetup.get()) { e.textContent = P.t("su.3.errHours"); return; }
      const r = await P.api().finish_setup($("suCurl").value, carrySetup.get(), suData.vac, suData.left, suData.test, $("suAuto").checked);
      if (r.ok && r.warning) P.toast(r.warning, 7000);
      if (!r.ok) { e.textContent = r.error; if (/curl/i.test(r.error)) { $("suMsg1").textContent = r.error; suShow(1); } return; }
      box.hidden = true; P.live = r.state; P.emit("state", r.state); P.changed();
      P.toast(P.t(suData.test ? "su.done.test" : "su.done"));
    };
    suShow(1);
  };
})();
