"""Sărbătorile legale cu zi liberă (Codul muncii, art. 139) și numele lor."""
from datetime import date

from core import orthodox_easter, ro_holiday_names, ro_holidays


def test_names_cover_exactly_the_holidays():
    for y in (2025, 2026, 2027, 2030):
        assert set(ro_holiday_names(y)) == ro_holidays(y)


def test_2026_list():
    n = ro_holiday_names(2026)
    assert orthodox_easter(2026) == date(2026, 4, 12)
    assert n[date(2026, 4, 10)] == "Vinerea Mare"
    assert n[date(2026, 4, 13)] == "Paștele"
    assert n[date(2026, 5, 31)] == "Rusaliile" and n[date(2026, 6, 1)] == "Ziua Copilului · Rusaliile"
    assert n[date(2026, 11, 30)] == "Sf. Andrei" and n[date(2026, 12, 1)] == "Ziua Națională"
    assert n[date(2026, 1, 6)] == "Boboteaza" and n[date(2026, 1, 7)] == "Sf. Ioan"
    assert len(ro_holidays(2026)) == 16          # 17 zile din lege; 1 iunie = a doua zi de Rusalii în 2026
