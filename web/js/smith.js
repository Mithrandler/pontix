/* smith.js — fierarul din dreapta cronometrului (desen original Pontix): lucru = bate pe nicovală, pauză = bea apă, nepontat = stă jos.
   Generat din pontix-variante-azi/fierar.html (previzualizarea aprobată). Desenat cu fața spre dreapta; în card SVG-ul e oglindit (scaleX(-1)) din smith.css. */
(function () {
  "use strict";
  const SH = '<ellipse cx="62" cy="91" rx="56" ry="4" fill="rgba(0,0,0,.35)"/>';
  const ANVIL = '<g class="f-anv"><path d="M86 90 L90 80 L104 80 L108 90Z" fill="var(--iron2)"/><rect x="91" y="69" width="12" height="12" fill="var(--iron2)"/>' +
    '<path d="M76 64 H110 Q121 64 127 59 Q122 70 110 70 H80 Q76 70 76 67Z" fill="var(--iron)"/><rect x="76" y="63.6" width="34" height="1.8" rx=".9" fill="var(--iron3)"/></g>';
  const LEGS = '<path d="M44 63 L40 86" stroke="var(--fpants)" stroke-width="7.5" stroke-linecap="round"/><rect x="33" y="84" width="12" height="6" rx="2.5" fill="var(--fboot)"/>' +
    '<path d="M48 63 L54 86" stroke="var(--fpants2)" stroke-width="7.5" stroke-linecap="round"/><rect x="50" y="84" width="13" height="6" rx="2.5" fill="var(--fboot)"/>';
  const HEAD = (x, y) => `<rect x="${x - 3}" y="${y + 8}" width="6" height="5" rx="2" fill="var(--skin2)"/><circle cx="${x}" cy="${y}" r="9" fill="var(--skin)"/>` +
    `<circle cx="${x - 4.5}" cy="${y + 1}" r="2" fill="var(--skin2)"/>` +
    `<path d="M${x - 7.5} ${y + 1.5} Q${x - 6} ${y + 11.5} ${x + 1} ${y + 11.5} Q${x + 7.5} ${y + 11} ${x + 8.6} ${y + 3.5} Q${x + 5} ${y + 6.5} ${x + 1} ${y + 6} Q${x - 4} ${y + 5.5} ${x - 7.5} ${y + 1.5}Z" fill="var(--beard)"/>` +
    `<path d="M${x + 2.6} ${y + 5.2} q2 -1.2 4 0" fill="none" stroke="var(--beard)" stroke-width="1.8" stroke-linecap="round"/>` +
    `<ellipse class="m-blink" cx="${x + 4.5}" cy="${y - .5}" rx="1.3" ry="1.5" fill="#1b1d22"/>` +
    `<path d="M${x + 2.5} ${y - 3.6} h4" stroke="var(--beard)" stroke-width="1.3" stroke-linecap="round"/>` +
    `<path d="M${x - 9.4} ${y - 1} a9.5 9.5 0 0 1 18.8 -1.6 Q${x} ${y - 5.2} ${x - 9.4} ${y - 1}Z" fill="var(--band)"/>` +
    `<path d="M${x - 9} ${y - 2} l-4.5 -2.5 l1 4.2Z M${x - 9} ${y - 1} l-4 3 l4.2 .8Z" fill="var(--band2)"/>`;
  const TORSO = '<rect x="36" y="37" width="21" height="29" rx="7" fill="var(--fshirt)"/>' +
    '<path d="M37.5 42 h18 v28 a3 3 0 0 1 -3 3 h-12 a3 3 0 0 1 -3 -3z" fill="var(--apron)"/><path d="M40 42 L44 37 M53 42 L49 37" stroke="var(--apron2)" stroke-width="1.6"/>' +
    '<rect x="41" y="56" width="11" height="6" rx="1.2" fill="var(--apron2)"/>';
  const SPARKS = [["-12px", "-12px", "#ffd36b", 1.5], ["-4px", "-16px", "#fff1b0", 1.2], ["8px", "-13px", "#ffb84a", 1.3], ["14px", "-6px", "#ffd36b", 1.1], ["-15px", "-3px", "#ff9a3d", 1], ["4px", "-19px", "#ffe9a0", 1]]
    .map(([dx, dy, c, r]) => `<circle class="f-sp" cx="88" cy="60" r="${r}" fill="${c}" style="--dx:${dx};--dy:${dy}"/>`).join("");
  /* brațul cu ciocanul, în poziția de lovire (rotit în jurul umărului 50,43) */
  const SWING = '<g class="f-swing"><path d="M50 43 L58 47" stroke="var(--fshirt)" stroke-width="6.5" stroke-linecap="round"/><path d="M57 46.5 L64 50" stroke="var(--skin)" stroke-width="5" stroke-linecap="round"/>' +
    '<path d="M62 50 L87 50" stroke="var(--wood)" stroke-width="3.4" stroke-linecap="round"/><rect x="82" y="42.6" width="9" height="17.4" rx="1.6" fill="var(--steel2)"/><rect x="82" y="42.6" width="2.4" height="17.4" rx="1" fill="#e3e8ef"/>' +
    '<circle cx="64" cy="50" r="3.4" fill="var(--skin)"/></g>';
  const TONGS = '<g class="f-tongs"><path d="M43 45 L52 54" stroke="var(--fshirt2)" stroke-width="6" stroke-linecap="round"/><path d="M51 53 L58 60" stroke="var(--skin2)" stroke-width="4.6" stroke-linecap="round"/>' +
    '<path d="M58 60 L87 61.3 M58 61.6 L87 62.6" stroke="#5a616d" stroke-width="1.5" stroke-linecap="round"/><circle cx="58" cy="60.6" r="3.1" fill="var(--skin2)"/></g>';
  P.SMITH = {
    work: `<svg class="fw" aria-hidden="true" viewBox="0 0 130 96">${SH}${ANVIL}<rect class="f-hot" x="84" y="60.4" width="17" height="3.6" rx="1.4" fill="var(--hot)"/>` +
      `` +
      `${SPARKS}<g class="f-body">${TONGS}${LEGS}${TORSO}${HEAD(47, 27)}${SWING}</g></svg>`,
    rest: `<svg class="fr" aria-hidden="true" viewBox="0 0 130 96">${SH}${ANVIL}<rect x="84" y="60.4" width="17" height="3.6" rx="1.4" fill="var(--hot2)"/>` +
      `<g class="m-breath"><path d="M44 45 L57 54 L66 61" fill="none" stroke="var(--fshirt2)" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>` +
      `<path d="M66 60 L66 84" stroke="var(--wood)" stroke-width="3.4" stroke-linecap="round"/><rect x="60" y="82" width="12" height="8" rx="1.6" fill="var(--steel2)"/><circle cx="66" cy="60.5" r="3.2" fill="var(--skin2)"/>` +
      `${LEGS}${TORSO}${HEAD(47, 27)}` +
      `<g class="f-drink"><path d="M52 44 L63 41" stroke="var(--fshirt)" stroke-width="6.5" stroke-linecap="round"/><path d="M63 41 L63 30" stroke="var(--skin)" stroke-width="5" stroke-linecap="round"/><g transform="translate(-5.5 -0.5) rotate(62 58.5 33)"><rect x="54.5" y="13" width="8" height="17" rx="2.6" fill="rgba(190,225,255,.22)" stroke="#cfe8ff" stroke-width="1"/><rect x="55.3" y="20" width="6.4" height="9.2" rx="1.8" fill="#4ea9f5" opacity=".85"/><rect x="56.6" y="29.5" width="3.8" height="3.6" rx="1" fill="rgba(190,225,255,.35)" stroke="#cfe8ff" stroke-width=".9"/><path d="M56.2 15 v12" stroke="#ffffff" stroke-width="1" stroke-linecap="round" opacity=".7"/></g><circle cx="63" cy="29" r="3.3" fill="var(--skin)"/></g></g></svg>`,
    sit: `<svg class="fs" aria-hidden="true" viewBox="0 0 130 96">${SH}${ANVIL}<rect x="84" y="60.4" width="17" height="3.6" rx="1.4" fill="var(--iron3)"/>` +
      `<path d="M58 88 L84 86" stroke="var(--wood)" stroke-width="3.2" stroke-linecap="round"/><rect x="80" y="81" width="8" height="9" rx="1.5" fill="var(--steel2)" transform="rotate(-4 84 86)"/>` +
      `<rect x="22" y="68" width="30" height="5" rx="2" fill="var(--wood)"/><path d="M26 73 L24 90 M48 73 L50 90" stroke="var(--crate2)" stroke-width="3" stroke-linecap="round"/>` +
      `<g class="m-breath"><path d="M37 46 L50 60 L57 62" fill="none" stroke="var(--fshirt2)" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>` +
      `<path d="M38 66 L56 66 L56 86" fill="none" stroke="var(--fpants2)" stroke-width="7.5" stroke-linecap="round" stroke-linejoin="round"/><rect x="52" y="84" width="13" height="6" rx="2.5" fill="var(--fboot)"/>` +
      `<g transform="translate(-7 2)">${TORSO}${HEAD(47, 27)}</g>` +
      `<path d="M45 47 L54 58 L60 60" fill="none" stroke="var(--fshirt)" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round"/><circle cx="60" cy="60.5" r="3.3" fill="var(--skin)"/></g></svg>`,
  };
})();
