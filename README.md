<p align="center"><img src="assets/pontix.png" width="112" alt="Pontix"></p>

# Pontix

Aplicație de pontaj pentru Windows: stă în system tray, pontează prin comanda (curl) a sistemului firmei tale și îți arată, în română sau engleză, cât ai lucrat, cât ai de recuperat și când poți pleca.

- **Azi** — ceas cu inel de progres, cronometru, program (cu pauza inclusă), lucrat, pauză, „Ai de recuperat / Ai în plus”, ora de plecare, butonul de pontare.
- **Calendar** — Lună · Săptămână · Zi; tipul zilei: **Lucrată**, **Odihnă** (concediu de odihnă, scade din zilele pe an) sau **Familie** (eveniment familial, zile date de stat: deces, căsătorie, naștere — nu scad din concediu), notă pe zi.
- **Statistici** — prezentare, zile, grafice, an; export CSV, raport PDF, închiderea lunii.
- **Setări** — conexiune (comanda curl), program, concediu, mementouri, pornire cu Windows, actualizări.
- Icon în tray colorat după stare (lucru / pauză / nimic), notificări, popup de pauză, scurtătură globală.
- **Română / English** — comutator „RO | EN” în bara de sus (implicit română, se salvează și se aplică imediat, inclusiv în tray, notificări, raport și CSV).

Nicio pagină nu derulează; interfața are temă închisă și fontul Inter inclus.

## Instalare
1. Descarcă `Pontix.zip` din [Releases](../../releases/latest).
2. Dezarhivează-l într-un folder în care poți scrie, de ex. `C:\Pontix` (nu în Program Files).
3. Pornește `Pontix.exe`. La prima pornire se deschide Setări: lipește comanda curl cu care pontezi și apasă Salvează.
4. Opțional: Setări › Aplicație › „Pornește cu Windows”.

Dacă Windows blochează fișierele descărcate, rulează o dată `Deblocheaza.bat` din același folder.

## Actualizări
Aplicația verifică o dată pe oră dacă există o versiune nouă în acest repo. Dacă există, o descarcă, verifică suma de control (SHA-256) și te anunță; se instalează automat la următoarea pornire sau imediat din **Setări › Aplicație › Actualizează acum**. Datele tale nu sunt atinse.

## Datele tale
Toate datele stau local, în folderul `Pontix-date` de lângă `Pontix.exe` (evenimente, zile libere, note, `config.json`, backup zilnic). Executabilul nu conține nicio adresă sau token. `config.json` conține adresa de pontaj a firmei tale: **nu da folderul `Pontix-date` altcuiva**. Instalările vechi (`Pontaj-date`) sunt mutate automat.

## Dezvoltare
- Python 3.12: `python -m pip install -r requirements.txt`, apoi `python app.py` (datele în `%APPDATA%\pontix`) sau `python app.py --dry-run` (nu trimite nimic la server).
- Build: `build.bat` → `dist\Pontix\` și `dist\Pontix.zip` (fără date).
- Teste: `python -m pytest tests`, `node tests/test_core.mjs`, `node tests/test_web_util.mjs` și `node tests/test_i18n.mjs`. Texte noi: câte o cheie în ambele limbi, în `i18n.py` (Python) și `web/js/i18n.js` (interfață).
- Versiune nouă: mărește `VERSION` în `version.py`, apoi `release.ps1`.

Structură: `core.py` (calcul), `controller.py` (legătura UI ↔ calcul), `app.py` (tray, ferestre), `updater.py` + `update_service.py` (actualizări), `web/` (interfața: HTML, `css/`, `js/`).

## Licență
[Apache 2.0](LICENSE). Componentele terțe și licențele lor sunt în [NOTICE](NOTICE).
