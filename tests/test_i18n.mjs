// Rulare: node tests/test_i18n.mjs  (web/js/i18n.js: aceleași chei în ro și en, interpolare, limbă, formatări în engleză)
import fs from "node:fs";
import vm from "node:vm";
import assert from "node:assert/strict";

const load = (...files) => {
  const ctx = { window: {}, console };
  vm.createContext(ctx);
  for (const f of files) vm.runInContext(fs.readFileSync(new URL("../web/js/" + f, import.meta.url), "utf8"), ctx);
  return ctx.window.P;
};
const P = load("i18n.js", "util.js");
const { ro, en } = P.I18N;

// paritate: exact aceleași chei, aceleași tipuri, aceleași lungimi de liste, aceleași {variabile}
const keys = o => Object.keys(o).sort();
assert.deepEqual(keys(ro).filter(k => !(k in en)), [], "chei lipsă în en");
assert.deepEqual(keys(en).filter(k => !(k in ro)), [], "chei lipsă în ro");
const vars = s => (typeof s === "string" ? (s.match(/\{\w+\}/g) || []).sort().join(",") : "");
for (const k of Object.keys(ro)) {
  assert.equal(Array.isArray(ro[k]), Array.isArray(en[k]), "tip diferit: " + k);
  if (Array.isArray(ro[k])) assert.equal(ro[k].length, en[k].length, "lungime listă: " + k);
  else assert.equal(vars(ro[k]), vars(en[k]), "variabile diferite: " + k);
  if (!Array.isArray(ro[k]) && ro[k] !== "" && !/^(TEST|Calendar|Română|English)$/.test(ro[k])) assert.notEqual(en[k], "", "en gol: " + k);
}

// fiecare cheie P.t("...") / data-i18n din cod există (în ambele limbi)
const used = new Set();
for (const f of ["today", "calendar", "stats", "settings", "help", "router", "api", "util"].map(n => n + ".js").concat(["../index.html", "../popup.html"])) {
  const src = fs.readFileSync(new URL("../web/js/" + f, import.meta.url), "utf8");
  for (const m of src.matchAll(/P\.(?:t|tn)\(\s*(?:\w+\s*,\s*)?"([\w.]*\w)"/g)) used.add(m[1]);
  for (const m of src.matchAll(/data-i18n(?:-title|-aria|-ph)?="([\w.]+)"/g)) used.add(m[1]);
}
// chei construite dinamic (prefix + id)
for (const id of ["luna", "saptamana", "zi", "an"]) used.add("cal." + id);
for (const id of ["prezentare", "zile", "grafice"]) used.add("st." + id);
for (const id of ["toate", "abateri", "fara", "libere"]) used.add("st.f." + id);
for (const id of ["cron", "diff", "evol", "pauze"]) used.add("st.c." + id);
for (const id of ["conexiune", "program", "inceput", "concediu", "prior", "mementouri", "finalzi", "aplicatie"]) used.add("set.sec." + id);
for (const id of ["pontez", "cifre", "greseli", "notificari"]) { used.add("hlp.t." + id); for (let i = 1; i <= 5; i++) { used.add(`hlp.${id}.q${i}`); used.add(`hlp.${id}.a${i}`); } }
for (let i = 0; i < 5; i++) used.add("reason." + i);
for (const k of used) { assert(k in ro, "lipsă în ro: " + k); assert(k in en, "lipsă în en: " + k); }

// interpolare, rezervă, plural
assert.equal(P.lang, "ro");
assert.equal(P.t("st.exported", { path: "a.csv" }), "Exportat: a.csv");
assert.equal(P.t("cheie.inexistenta"), "cheie.inexistenta");
assert.equal(P.t("today.late", { n: 0 }), "întârziere 0 min — anunță!");
assert.equal(P.tn(1, "day.one", "day.many"), "1 zi");
assert.equal(P.tn(3, "day.one", "day.many"), "3 zile");
assert.equal(P.setLang("xx"), false);
assert.equal(P.lang, "ro");

// engleză
assert.equal(P.setLang("en"), true);
assert.equal(P.lang, "en");
assert.equal(P.locale(), "en-GB");
assert.equal(P.tn(1, "day.one", "day.many"), "1 day");
assert.equal(P.tn(3, "day.one", "day.many"), "3 days");
assert.equal(P.roDur(-393), "6 hours and 33 minutes");
assert.equal(P.roDur(61), "1 hour and 1 minute");
assert.equal(P.roDur(0), "0 minutes");
assert.equal(P.roBal(-360).lbl, "You need to make up");
assert.equal(P.roBal(15).lbl, "You have extra");
assert.equal(P.roBal(0).lbl, "You're up to date");
assert.equal(P.roBalShort(-360), "6 hours to make up");
assert.equal(P.roDurShort(80), "1 hour and 20 min");
assert.equal(P.overTodayHtml(9, -338), 'made up today <b class="pos">+9 min</b>');
assert.equal(P.fmt.dlong("2026-11-26"), "Thursday, 26 November");
assert.equal(P.fmt.dshort("2026-11-30"), "mon 30.11");
assert.equal(P.fmt.monthTitle(2026, 12), "December 2026");
assert.equal(P.KIND.concediu, "Vacation");
assert.equal(P.t("today.reach", { tl: P.tn(8, "today.h1", "today.hN") }), "8 hours done at");

// română neschimbată după revenire
P.setLang("ro");
assert.equal(P.roDur(-393), "6 ore și 33 de minute");
assert.equal(P.fmt.dlong("2026-11-26"), "joi, 26 noiembrie");
assert.equal(P.t("today.reach", { tl: P.tn(8, "today.h1", "today.hN") }), "Faci 8 ore la");

// ascultători + stocare absentă (node) nu strică nimic
let seen = null; P.onLang(c => { seen = c; });
P.setLang("en"); assert.equal(seen, "en");
P.setLang("en"); seen = null; assert.equal(seen, null);       // aceeași limbă: fără anunț

console.log("testele i18n.js au trecut (" + Object.keys(ro).length + " chei, " + used.size + " folosite)");
