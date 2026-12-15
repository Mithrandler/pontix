# Cum structurează aplicațiile de time tracking interfața (cercetare, nov 2026)

Surse: documentația și paginile proiectelor; unele detalii vin din agregatoare/bloguri (marcate), deci verifică pe aplicațiile live dacă ai nevoie de exactitate.

| Aplicație | Navigare principală | Cum sunt organizate rapoartele / vederile |
|---|---|---|
| **Kimai** (PHP, open source) — [docs](https://www.kimai.org/documentation/) | Timesheet · Weekly hours · Calendar · Invoices · Export · Reporting · Dashboard (+ administrare: clienți, proiecte, activități, tag-uri, utilizatori, program de lucru, absențe) | **Calendar** cu vederi lună/săptămână/zi (felii de 15 min, drag-and-drop) — [calendar](https://www.kimai.org/documentation/calendar.html). **Weekly hours** = tabel tip spreadsheet, o săptămână, rând = proiect/activitate, coloană = zi — [weekly](https://www.kimai.org/documentation/weekly-times.html). **Dashboard** = widget-uri cu statistici. **Export** separat de **Reporting** (XLSX/PDF/CSV/HTML). |
| **solidtime** (Laravel+Vue, AGPL) — [site](https://www.solidtime.io/), [repo](https://github.com/solidtime-io/solidtime) | Timer persistent în bara laterală; Dashboard, Time (listă + calendar + timesheet săptămânal), Reporting, Proiecte/Clienți | Pauzele sunt separate de timpul lucrat în toate vederile și rapoartele; rapoarte cu filtre/grupări și link partajabil. (Etichetele exacte ale meniului nu au putut fi confirmate din surse — verifică în aplicația live.) |
| **Toggl Track** — [rapoarte](https://support.toggl.com/en/articles/4946078-overview-of-reports-in-the-track-webapp) | Timer · Calendar · Reports · … | Rapoarte pe **file**: Summary · Detailed · Workload (fostul Weekly) · Profitability · My Reports; export PDF/CSV/Excel. Timer: vedere listă sau timeline zi/săptămână. |
| **Clockify** — [rapoarte](https://clockify.me/help/getting-started/understand-use-your-reports) | Time tracker · Calendar · Dashboard · Reports · Attendance … | 3 rapoarte principale: **Summary** (grupat pe proiect/client/user/tag/dată), **Detailed** (fiecare intrare), **Weekly** (o săptămână). Calendar și Attendance sunt funcții separate. |
| **TimeTagger** (GPL) — [recenzie](https://maketecheasier.com/timetagger-time-tracker-improves-productivity) | Tracker (timeline interactiv) · Reports · Settings | **Timeline-first**: ziua în blocuri colorate; rapoarte zilnice/săptămânale/lunare din aceleași tag-uri; ținte. Foarte puțin meniu. |
| **ActivityWatch** — [UI](https://docs.activitywatch.net/en/latest/features/user-interface.html) | Activity · Timeline · (Stopwatch, Raw data, Settings) | Dashboard „Activity” cu cele mai folosite aplicații pe zi + Timeline; filtre pe perioadă comune. |
| **Traggo** (GPL) — [articol](https://www.linuxlinks.com/traggo-self-hosted-tag-based-time-tracking/) | Dashboard · Timespans (listă) · Calendar | Dashboard-uri configurabile cu diagrame + listă + calendar; foarte „form-driven”. |

## Tipare comune (de reținut)
1. **Meniu principal mic (3–6 elemente).** Orice altceva e submeniu sau pagină secundară.
2. **Rapoartele au sub-file la același nivel** (Summary / Detailed / Weekly …), cu **o singură bară de perioadă și filtre** deasupra, partajată de sub-file; perioada rămâne când schimbi sub-fila.
3. **Ordinea unei pagini de statistici:** rând de carduri KPI → un grafic principal → tabel detaliat (de la general la detaliu).
4. **Calendar cu comutator Lună / Săptămână / Zi** și panou lateral/slide-over pentru ziua selectată; ziua = timeline cu blocuri.
5. **Export într-un singur loc** (colțul din dreapta sus al raportului), nu împrăștiat.
6. **Timerul este mereu accesibil** (bară/sidebar) — la Pontaj e ecranul Azi + status în tray.
7. **Setări cu navigare laterală pe secțiuni**, nu o singură pagină lungă.

## Aplicare la Pontaj (decis)
Meniu principal: **Azi · Calendar · Statistici · Setări**.
- **Calendar**: comutator Lună | Săptămână (timeline pe zile cu blocuri lucru/pauză, ca în TimeTagger/Kimai) | Zi; panou de zi (evenimente, tip zi, notă).
- **Statistici** (bară de perioadă Lună ◂ ▸ / An + sub-file): **Prezentare** (carduri KPI: lucrat/țintă, de recuperat, zile fără pontaj, concediu; săptămâna) · **Zile** (tabel detaliat, tip „Detailed”) · **Grafice** (cronologie, +/− pe zi, evoluție, pauze) · **An** (hartă + luni). Export CSV / Raport PDF / Închide luna sus-dreapta.
- **Setări** cu submeniu lateral: Conexiune · Program și ore · Concediu · Ore dinainte · Mementouri · Aplicație.
