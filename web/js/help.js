/* help.js — ecranul „Ajutor": întrebări simple, răspunsuri scurte, pentru colegi ne-tehnici.
   Rute: help/pontez | help/cifre | help/greseli | help/notificari. Un singur răspuns deschis o dată (fără derulare).
   Textele sunt în i18n.js (chei hlp.<temă>.q1/a1 …), deci urmează limba aleasă. */
(function () {
  "use strict";
  const TOPICS = [
    { id: "pontez", icon: "clock" },
    { id: "cifre", icon: "check" },
    { id: "greseli", icon: "refresh" },
    { id: "notificari", icon: "bell" },
  ];
  const label = t => P.t("hlp.t." + t.id);
  const qa = t => [1, 2, 3, 4, 5].map(i => [P.t(`hlp.${t.id}.q${i}`), P.t(`hlp.${t.id}.a${i}`)]);
  let el = null, built = false, side = null, cur = "pontez", open = 0;

  /* ---- Despre: card jos în stânga, sub meniu (siglă, versiune, autor, linkuri); licența și componentele se văd în aplicație ---- */
  let about = null;
  const GH = `<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M8 0a8 8 0 0 0-2.53 15.59c.4.07.55-.17.55-.38v-1.34c-2.23.48-2.7-1.07-2.7-1.07-.36-.92-.89-1.17-.89-1.17-.73-.5.06-.49.06-.49.8.06 1.23.83 1.23.83.72 1.22 1.87.87 2.33.67.07-.52.28-.87.5-1.07-1.78-.2-3.65-.89-3.65-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82a7.6 7.6 0 0 1 4 0c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.28.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48v2.2c0 .21.15.46.55.38A8 8 0 0 0 8 0Z"/></svg>`;
  const abtCard = () => `<section class="abt" data-r="abt"><div class="abt-h"><img class="abt-logo" src="img/logo.svg" alt="">
      <div><div class="abt-t"><b>Pontix</b> <span class="abt-v" data-r="ver"></span></div><div class="abt-by">© 2026 Mithrandler</div></div></div>
      <div class="abt-d">${P.t("abt.desc")}</div>
      <div class="abt-l"><button type="button" data-a="gh" ${P.tipAttr(P.t("abt.ghTip"))}>${GH}GitHub</button><button type="button" data-a="lic">${P.ICON("doc")}${P.t("abt.license")}</button>` +
      `<button type="button" data-a="parts">${P.ICON("list")}${P.t("abt.parts")}</button><button type="button" data-a="data">${P.ICON("folder")}${P.t("abt.data")}</button></div></section>`;

  function parts(notice) {   // liniile „- Nume (licență) - cale” din NOTICE
    return notice.split(/\r?\n/).filter(l => l.startsWith("- ")).map(l => {
      const m = l.slice(2).match(/^(.*?)\s*\(([^)]*)\)/);
      return m ? `<li><b>${P.fmt.esc(m[1])}</b><span>${P.fmt.esc(m[2])}</span></li>` : `<li><b>${P.fmt.esc(l.slice(2))}</b></li>`;
    }).join("");
  }

  function dialog(title, body) {
    const ov = document.createElement("div");
    ov.className = "abt-ov";
    ov.innerHTML = `<div class="abt-dlg" role="dialog" aria-modal="true"><div class="abt-dh"><b>${P.fmt.esc(title)}</b>` +
      `<button type="button" class="abt-x" aria-label="${P.fmt.esc(P.t("abt.close"))}">×</button></div><div class="abt-db" data-scroll-ok>${body}</div></div>`;
    const close = () => { ov.remove(); document.removeEventListener("keydown", esc); };
    const esc = e => { if (e.key === "Escape") close(); };
    ov.onclick = e => { if (e.target === ov || e.target.closest(".abt-x")) close(); };
    document.addEventListener("keydown", esc);
    document.body.append(ov);
    ov.querySelector(".abt-x").focus();
  }

  async function fillAbout() {
    const box = el && el.querySelector('[data-r="abt"]');
    if (!box) return;
    try { about = about || await window.pywebview.api.about(); } catch (e) { about = null; }
    const a = about || {};
    box.querySelector('[data-r="ver"]').textContent = a.version ? "v" + a.version : "";
    const dataBtn = box.querySelector('[data-a="data"]');
    if (a.data_dir) dataBtn.dataset.tip = P.t("abt.dataTip", { p: a.data_dir });
    box.querySelectorAll(".abt-l button").forEach(b => b.onclick = async () => {
      const k = b.dataset.a, api = window.pywebview.api;
      if (k === "lic") return dialog(P.t("abt.license"), `<pre class="abt-pre">${P.fmt.esc(a.license || "Apache License 2.0")}</pre>`);
      if (k === "parts") return dialog(P.t("abt.partsTitle"), `<ul class="abt-parts">${parts(a.notice || "")}</ul>`);
      const r = await (k === "gh" ? api.open_repo() : api.open_data_folder()).catch(() => null);
      if (!r || !r.ok) P.toast(P.t("abt.noOpen"));
    });
  }

  function build(root) {
    el = root;
    root.innerHTML = `<div class="hlp"><div class="hlp-left">${abtCard()}</div><div class="hlp-main"><h2 class="hlp-h" data-r="h"></h2><div class="hlp-list" data-r="list"></div>
      <p class="hlp-foot">${P.t("hlp.foot")}</p></div></div>`;
    side = P.ui.side(TOPICS.map(t => ({ id: t.id, label: label(t), icon: t.icon })), cur, id => P.nav("help/" + id));
    root.querySelector(".hlp-left").prepend(side.el);
    built = true;
    fillAbout();
  }

  function show(id) {
    if (!TOPICS.some(t => t.id === id)) id = "pontez";
    const t = TOPICS.find(x => x.id === id);
    if (id !== cur) open = 0;
    cur = id; side.set(id);
    el.querySelector('[data-r="h"]').innerHTML = `<span class="hic">${P.ICON(t.icon)}</span>${label(t)}`;
    el.querySelector('[data-r="list"]').innerHTML = qa(t).map((x, i) =>
      `<div class="hq${i === open ? " on" : ""}" data-i="${i}"><button type="button" class="hq-b"><span>${x[0]}</span><i aria-hidden="true">›</i></button>` +
      `<div class="hq-a">${x[1]}</div></div>`).join("");
    el.querySelectorAll(".hq-b").forEach(b => b.onclick = () => {
      const q = b.parentElement, was = q.classList.contains("on");
      el.querySelectorAll(".hq").forEach(x => x.classList.remove("on"));
      if (!was) q.classList.add("on");
      open = was ? -1 : +q.dataset.i;
    });
  }

  P.router.register("help", {
    mount(root, sub, fresh) {
      if (!built) build(root);
      show(sub || cur);
      // intrare în cascadă: meniul lateral (doar la deschiderea ecranului), titlul, întrebările, nota de jos
      if (fresh) P.enter([...(fresh === "enter" ? root.querySelectorAll(".hlp-left > .side, .abt") : []), root.querySelector(".hlp-h"), ...root.querySelectorAll(".hq"), root.querySelector(".hlp-foot")]);
    },
    unmount() {},
    reset() { built = false; if (el) el.innerHTML = ""; },
  });
})();
