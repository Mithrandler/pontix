// Rulare: node tests/test_core.mjs  (extrage logica din pontaj.html și o testează)
import fs from "node:fs";
import vm from "node:vm";
import assert from "node:assert/strict";

const html = fs.readFileSync(new URL("../pontaj.html", import.meta.url), "utf8");
const code = html.match(/<script id="core">([\s\S]*?)<\/script>/)[1];
const ctx = {};
vm.createContext(ctx);
vm.runInContext(code + "\nthis.api={WORK,REST,orthodoxEaster,roHolidays,summarizeDay,monthSummary,balance,currentStatus,nextKind,estimatedDeparture,fmt,ymd};", ctx);
const A = ctx.api;
const H = 3600e3, M = 60e3;
const st = (events = [], daysOff = {}) => ({ events, daysOff });
const ev = (day, hm, k) => ({ t: `${day}T${hm}:00`, k });
const at = (day, hm) => new Date(`${day}T${hm}:00`);

assert.equal(A.ymd(A.orthodoxEaster(2025)), "2025-04-20");
assert.equal(A.ymd(A.orthodoxEaster(2026)), "2026-04-12");
assert(A.roHolidays(2026).has("2026-04-10") && A.roHolidays(2026).has("2026-06-01"));

// zi normală
let d = "2026-11-23";
let s = st([ev(d, "08:00", "WORK"), ev(d, "12:00", "REST"), ev(d, "12:30", "WORK"), ev(d, "16:30", "REST")]);
let r = A.summarizeDay(s, d, at("2026-11-24", "07:00"));
assert.equal(r.worked, 8 * H); assert.equal(r.rested, 30 * M); assert.equal(r.diff, 0);
assert.equal(r.departure.getHours(), 16);

// pauză lungă = -30 min
d = "2026-11-24";
s = st([ev(d, "08:00", "WORK"), ev(d, "12:00", "REST"), ev(d, "13:00", "WORK"), ev(d, "16:30", "REST")]);
assert.equal(A.summarizeDay(s, d, at("2026-11-25", "07:00")).diff, -30 * M);

// interval deschis azi + estimare + next
d = "2026-11-25";
s = st([ev(d, "08:00", "WORK")]);
assert.equal(A.summarizeDay(s, d, at(d, "12:00")).worked, 4 * H);
assert.equal(A.estimatedDeparture(s, at(d, "12:00")).getHours(), 16);
assert.equal(A.currentStatus(s, at(d, "12:00")), "WORK");
assert.equal(A.nextKind(s, at(d, "12:00")), "REST");
assert.equal(A.nextKind(st([ev("2026-11-24", "16:30", "REST")]), at(d, "08:00")), "WORK");

// zile libere, weekend, sărbătoare
s = st([], { "2026-11-26": "CONCEDIU" });
assert.equal(A.summarizeDay(s, "2026-11-26", at("2026-11-27", "09:00")).target, 0);
assert.equal(A.summarizeDay(s, "2026-11-28", at("2026-11-29", "09:00")).target, 0);
assert.equal(A.summarizeDay(s, "2026-11-30", at("2026-12-02", "09:00")).target, 0);

// sold peste două luni
s = st(["2026-10-30", "2026-11-02"].flatMap(x => [ev(x, "08:00", "WORK"), ev(x, "17:00", "REST")]));
const now = at("2026-11-02", "18:00");
assert.equal(A.balance(s, "2026-10-30", "2026-11-02", now), 2 * H);
assert.equal(A.monthSummary(s, 2026, 10, now).reduce((a, x) => a + x.diff, 0), 1 * H);
assert.equal(A.balance(s, "2026-10-30", "2026-11-02", now, -30 * M), 90 * M);

// format
assert.equal(A.fmt(5 * H + 24 * M + 30e3), "05:24:30");
assert.equal(A.fmt(-90 * M, true), "-01:30:00");
assert.equal(A.fmt(5 * M, true), "+00:05:00");

console.log("toate testele JS au trecut");
