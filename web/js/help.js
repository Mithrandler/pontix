/* help.js — ecranul „Ajutor": întrebări simple, răspunsuri scurte, pentru colegi ne-tehnici.
   Rute: help/pontez | help/cifre | help/greseli | help/notificari. Un singur răspuns deschis o dată (fără derulare). */
(function () {
  "use strict";
  const TOPICS = [
    { id: "pontez", icon: "clock", label: "Cum pontez", qa: [
      ["Cum pontez când vin la lucru?", "Deschide Pontix și apasă butonul mare <b>Începe lucrul</b>. Când scrie <b>WORKING</b>, timpul tău merge."],
      ["Cum iau pauză?", "Apasă <b>Mergi în pauză</b>. Când te întorci, apasă <b>Începe lucrul</b>. Pauza obligatorie e de 30 de minute și intră în program."],
      ["Cum plec acasă?", "La final apasă tot <b>Mergi în pauză</b>: aceea e ultima pontare a zilei. Aplicația îți arată bilanțul zilei și îți urează seară bună."],
      ["De ce butonul e gri și are o numărătoare?", "Serverul primește o pontare la cel puțin 2 minute. Așteaptă să se termine numărătoarea și apasă din nou."],
      ["Pot ponta fără să deschid fereastra?", "Da. Apasă <b>Ctrl + Alt + Shift + P</b> de oriunde și confirmă cu <b>Da</b>. Sau click dreapta pe iconița Pontix de lângă ceas (în dreapta jos) și alege <b>Comută</b>."],
    ] },
    { id: "cifre", icon: "check", label: "Cifrele din Azi", qa: [
      ["Ce arată ceasul și inelul?", "Inelul verde (WORKING) se umple până la cele 8 ore ale zilei. Când ești pe RESTING, inelul galben se golește încet: arată cât ți-a mai rămas din pauză."],
      ["Ce înseamnă „Lucrat 4:11 / 8:00”?", "Ai lucrat azi 4 ore și 11 minute din cele 8 ore pe care le ai de făcut."],
      ["Ce înseamnă „Ai de recuperat”?", "Câte ore îți lipsesc față de program, adunate din zilele trecute. Când lucrezi mai mult de 8 ore într-o zi, numărul scade. „Ai în plus” înseamnă că ai ore în plus."],
      ["Ce înseamnă „WORKING OVERTIME”?", "Ai trecut de cele 8 ore de azi. Ce lucrezi de acum se adaugă la orele recuperate sau la cele în plus."],
      ["Ce înseamnă „Faci 8 ore la” și „Poți pleca la”?", "În josul cardului vezi programul de azi și două ore. „Faci 8 ore la” e ora la care termini cele 8 ore de muncă (pauza nu se numără), cu „mai ai” timpul rămas. „Poți pleca la” e aceeași oră plus pauza care ți-a mai rămas de luat; dacă pauza e luată, ai o singură oră."],
    ] },
    { id: "greseli", icon: "refresh", label: "Am uitat sau am greșit", qa: [
      ["Am uitat să pontez. Ce fac?", "Intră în <b>Calendar</b>, apasă pe zi, scrie ora (de exemplu 08:30), alege WORK sau REST și apasă <b>Adaugă</b>. Corecția rămâne doar în Pontix: dacă e nevoie, anunță și firma."],
      ["Am pontat din greșeală. Cum șterg?", "<b>Calendar</b> → apasă pe zi → apasă ✕ lângă intervalul greșit."],
      ["Cum trec un concediu sau o zi liberă?", "<b>Calendar</b> → apasă pe zi → sus alege <b>Lucrată</b>, <b>Odihnă</b> (concediu de odihnă, scade din cele 21 de zile) sau <b>Familie</b> (eveniment familial, zile date de stat: deces, căsătorie, naștere — nu scad din concediu; alegi și motivul)."],
      ["Pot scrie o notă pe o zi?", "Da. În panoul zilei, scrie în câmpul de notă (de exemplu „doctor”) și apasă <b>Salvează</b>."],
      ["Ce înseamnă culorile din Calendar?", "Verde: ai lucrat mai mult decât trebuia. Roșu: ți-au lipsit ore. Fără culoare: ai făcut exact cât trebuia."],
    ] },
    { id: "notificari", icon: "bell", label: "Notificări și ferestre", qa: [
      ["Ce notificări pot primi?", "Când ai făcut cele 8 ore; după 7 ore, dacă nu ai luat pauza („Mai ai X minute de pauză pe care nu ți-ai luat”); când pleci, cu bilanțul zilei; și când recuperezi câte o oră."],
      ["Ce e fereastra „Pauza a depășit limita”?", "Pauza ta a trecut de 30 de minute. Apasă <b>Începe lucrul</b> când te întorci sau <b>Mai târziu</b> ca să o închizi pentru puțin timp."],
      ["Dacă plec de la calculator, ce se întâmplă?", "Nimic: rămâi pe WORKING până apeși tu pauză. Aplicația nu te mai întreabă și nu schimbă singură statusul."],
      ["Cum opresc o notificare?", "<b>Setări</b> → Mementouri, Final de zi sau Aplicație: fiecare notificare are un comutator."],
      ["Am închis fereastra. Unde a dispărut aplicația?", "Rămâne pornită lângă ceas (în dreapta jos). Click pe iconița Pontix o deschide din nou."],
    ] },
  ];
  let el = null, built = false, side = null, cur = "pontez", open = 0;

  function build(root) {
    el = root;
    root.innerHTML = `<div class="hlp"><div class="hlp-main"><h2 class="hlp-h" data-r="h"></h2><div class="hlp-list" data-r="list"></div>
      <p class="hlp-foot">Altă întrebare? Spune-i colegului care ți-a instalat aplicația.</p></div></div>`;
    side = P.ui.side(TOPICS.map(t => ({ id: t.id, label: t.label, icon: t.icon })), cur, id => P.nav("help/" + id));
    root.querySelector(".hlp").prepend(side.el);
    built = true;
  }

  function show(id) {
    if (!TOPICS.some(t => t.id === id)) id = "pontez";
    const t = TOPICS.find(x => x.id === id);
    if (id !== cur) open = 0;
    cur = id; side.set(id);
    el.querySelector('[data-r="h"]').innerHTML = `<span class="hic">${P.ICON(t.icon)}</span>${t.label}`;
    el.querySelector('[data-r="list"]').innerHTML = t.qa.map((qa, i) =>
      `<div class="hq${i === open ? " on" : ""}" data-i="${i}"><button type="button" class="hq-b"><span>${qa[0]}</span><i aria-hidden="true">›</i></button>` +
      `<div class="hq-a">${qa[1]}</div></div>`).join("");
    el.querySelectorAll(".hq-b").forEach(b => b.onclick = () => {
      const q = b.parentElement, was = q.classList.contains("on");
      el.querySelectorAll(".hq").forEach(x => x.classList.remove("on"));
      if (!was) q.classList.add("on");
      open = was ? -1 : +q.dataset.i;
    });
  }

  P.router.register("help", {
    mount(root, sub) { if (!built) build(root); show(sub || cur); },
    unmount() {},
  });
})();