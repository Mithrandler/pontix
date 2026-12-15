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

  function build(root) {
    el = root;
    root.innerHTML = `<div class="hlp"><div class="hlp-main"><h2 class="hlp-h" data-r="h"></h2><div class="hlp-list" data-r="list"></div>
      <p class="hlp-foot">${P.t("hlp.foot")}</p></div></div>`;
    side = P.ui.side(TOPICS.map(t => ({ id: t.id, label: label(t), icon: t.icon })), cur, id => P.nav("help/" + id));
    root.querySelector(".hlp").prepend(side.el);
    built = true;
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
      if (fresh) P.enter([...(fresh === "enter" ? root.querySelectorAll(".hlp > .side") : []), root.querySelector(".hlp-h"), ...root.querySelectorAll(".hq"), root.querySelector(".hlp-foot")]);
    },
    unmount() {},
    reset() { built = false; if (el) el.innerHTML = ""; },
  });
})();
