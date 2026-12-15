// Rulare: node tests/test_web_util.mjs  (testează web/js/util.js: formatări și textul total în română)
import fs from "node:fs";
import vm from "node:vm";
import assert from "node:assert/strict";

const code = fs.readFileSync(new URL("../web/js/util.js", import.meta.url), "utf8");
const ctx = { window: {}, console };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(new URL("../web/js/i18n.js", import.meta.url), "utf8"), ctx);   // se încarcă primul, ca în index.html
vm.runInContext(code, ctx);
const P = ctx.window.P;

// durate cu cuvinte (regula decisă)
assert.equal(P.roDur(360), "6 ore");
assert.equal(P.roDur(-393), "6 ore și 33 de minute");
assert.equal(P.roDur(61), "1 oră și 1 minut");
assert.equal(P.roDur(20 * 60 + 19), "20 de ore și 19 minute");
assert.equal(P.roDur(0), "0 minute");
assert.equal(P.roBal(-360).lbl, "Ai de recuperat");
assert.equal(P.roBal(15).lbl, "Ai în plus");
assert.equal(P.roBal(0).lbl, "Ești la zi");
assert.equal(P.roBalShort(-360), "6 ore de recuperat");

// formatări
assert.equal(P.fmt.fh(7 * 3600 + 26 * 60 + 37), "7:26");   // minute întregi (se taie, ca în Python / rapoarte)
assert.equal(P.fmt.fh(-1980), "−0:33");
assert.equal(P.fmt.fdiff(1800), "+0:30");
assert.equal(P.fmt.fhs(8 * 3600 + 25 * 60 + 40), "8:25:40");   // exact, pentru hover
assert.equal(P.fmt.fhs(-(5 * 3600 + 51 * 60 + 16)), "−5:51:16");
assert.equal(P.fmt.fdiffs(65), "+0:01:05");
assert.equal(P.fmt.hhmm(8 * 3600 + 25 * 60), "08:25");
assert.equal(P.fmt.dlong("2026-11-26"), "joi, 26 noiembrie");
assert.equal(P.fmt.dshort("2026-11-30"), "lun 30.11");
assert.equal(P.fmt.esc('<a "b">'), "&lt;a &quot;b&quot;&gt;");
assert.equal(P.fmt.fnum(2.5), "2,5");
assert.equal(P.fmt.hmToMin("130:33"), 130 * 60 + 33);
assert.equal(P.fmt.minToHm(8160), "136:00");

assert.equal(P.infoIcon('a "b"'), '<i class="info" data-tip="a &quot;b&quot;">i</i>');

// rândul „recuperat azi +9 min” (overtime-ul de azi, cifra verde)
assert.equal(P.roDurShort(9), "9 min");
assert.equal(P.roDurShort(80), "1 oră și 20 min");
assert.equal(P.roDurShort(120), "2 ore");
assert.equal(P.overTodayHtml(9, -338), 'recuperat azi <b class="pos">+9 min</b>');
assert.equal(P.overTodayHtml(30, 15), 'în plus azi <b class="pos">+30 min</b>');
assert.equal(P.overTodayHtml(0, -338), "");

// pulsul la ora FIXĂ a totalului
assert.equal(P.hourStep(-354), -6); assert.equal(P.hourStep(-301), -6); assert.equal(P.hourStep(-300), -5);
assert.equal(P.hourStep(-294), -5); assert.equal(P.hourStep(0), 0); assert.equal(P.hourStep(59), 0); assert.equal(P.hourStep(60), 1);
assert(P.hourStep(-300) > P.hourStep(-301));   // 5:01 → 5:00: pulsează
assert(!(P.hourStep(-294) > P.hourStep(-295))); // 4:55 → 4:54: nu

console.log("testele util.js au trecut");
