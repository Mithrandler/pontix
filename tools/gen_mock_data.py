"""Generează date de test realiste (scenariul utilizatorului: 138 din 144 în nov 2026) pentru capturile de UI.

Folosește Controller-ul real într-un folder temporar (post=None = nu trimite nimic nicăieri) și scrie
un JSON cu răspunsurile API-ului. Rulare:  python -I tools\\gen_mock_data.py [out.json]
Dacă adaugi metode noi în controller pe care UI-ul le apelează, adaugă-le aici în `out`.
"""
import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from controller import Controller          # noqa: E402
from core import DEFAULT_CONFIG, REST, WORK  # noqa: E402

out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tools" / "mock" / "data.json"
out_path.parent.mkdir(parents=True, exist_ok=True)

folder = Path(tempfile.mkdtemp())
cfg = dict(DEFAULT_CONFIG, start_date="2026-11-01", dry_run=True, employee_name="Ion Popescu", setup_done=True,
           vacation_used_before=14, vacation_used_before_year=2026)    # HR: 5 zile disponibile pe 26.11
c = Controller(folder, cfg, post=None, clock=lambda: datetime(2026, 11, 26, 12, 40))

# 25 nov: zi completă (7:26:37 lucrate). 26 nov: zi în curs.
for t, k in [("08:24:03", WORK), ("14:31:54", REST), ("15:04:57", WORK), ("15:32:58", REST), ("15:35:03", WORK),
             ("15:37:21", REST), ("15:39:58", WORK), ("15:49:29", REST), ("15:52:35", WORK), ("16:31:31", REST)]:
    c.add_event(f"2026-11-25T{t}", k)
for t, k in [("08:25:59", WORK), ("10:32:51", REST), ("10:34:56", WORK)]:
    c.add_event(f"2026-11-26T{t}", k)
c.set_prior("2026-11", "2026-11-24", 130 * 60 + 42 + 7 / 60, 136 * 60)   # TimeTrack Report: 138:08:44 din 144:00 până pe 25 nov → −5:51:16
c.set_note("2026-11-25", "deplasare")

data = {
    "state": c.state(), "month": c.month(2026, 11), "dashboard": c.dashboard(), "settings": c.settings(),
    "year": c.year(2026), "day": c.day("2026-11-25"), "prior": c.prior_list(),
    "update": {"current": "1.0.0", "latest": "1.0.0", "staged": None, "state": "la_zi", "message": "Ai ultima versiune.",
               "update_check": True},      # schimbă "staged" în "1.1.0" ca să vezi butonul „Actualizează acum”
}
out_path.write_text(json.dumps(data), encoding="utf-8")
print("scris:", out_path)
