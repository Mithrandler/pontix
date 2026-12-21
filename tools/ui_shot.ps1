# Captură de ecran a interfeței (Edge headless) cu API-ul mock, fără să pornești aplicația și fără server.
#   powershell -File tools\ui_shot.ps1 -Route home -Size 1000,700 -Out C:\tmp\azi.png
# Route: orice ia `window.__goto(route)` din aplicație (contractul noii interfețe) sau, pentru UI-ul vechi,
#        home | cal | yr | sum | set. Pentru submeniuri: ex. "stats/zile".
param(
  [string]$Route = "home",
  [string]$Size = "1000,700",
  [string]$Out = "$env:TEMP\pontaj-shot.png",
  [switch]$Regen,          # regenerează data.json din controller
  [switch]$Animations,     # lasă animațiile pornite (implicit sunt oprite ca să iasă cadre stabile)
  [string]$Day = "",       # ex. 2026-11-27: deschide ziua în Calendar (luna/zi); mock-ul are 25, 26 (azi) și 27.11 (Familie + motiv)
  [string]$Name = "",      # înlocuiește numele angajatului din antet (test nume lung)
  [string]$Lang = "ro",    # ro | en: limba interfeței (datele mock se generează în limba cerută: data.json / data-en.json)
  [string]$St = "",        # "" | REST (în pauză) | CD (WORK + cooldown 102 s) | NONE (nepontat): suprascrie starea din mock pentru capturi
  [string]$Click = "",     # selector CSS apăsat după încărcare (ex. ".abt-l [data-a=lic]" = fereastra cu licența)
  [switch]$Check           # nu face captură: verifică dacă vreun element derulează / își taie conținutul pe verticală
)
# -Check afișează „OK <ruta> <dimensiune>” sau lista elementelor care depășesc. Regula UI: fără scroll la 804,560
# (zona utilă a ferestrei minime 820×600 din app.py, fără bara de titlu) și la 984,660 (fereastra 1000×700; din 1.0.36 aplicația pornește la 820×600).
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$mockDir = Join-Path $PSScriptRoot "mock"; New-Item -ItemType Directory $mockDir -Force | Out-Null
if ($Lang -notin @("ro", "en")) { throw "Lang: ro sau en" }
$data = Join-Path $mockDir $(if ($Lang -eq "ro") { "data.json" } else { "data-$Lang.json" })
if ($Regen -or -not (Test-Path $data)) { python -I (Join-Path $PSScriptRoot "gen_mock_data.py") $data $Lang | Out-Null }
$enc = New-Object System.Text.UTF8Encoding($false)
$html = [IO.File]::ReadAllText((Join-Path $root "web\index.html"), $enc)
$json = [IO.File]::ReadAllText($data, $enc)
$base = "file:///" + ((Join-Path $root "web").Replace("\", "/")) + "/"
$nameJs = ConvertTo-Json -Compress -InputObject $Name
$dayJs = ConvertTo-Json -Compress -InputObject $Day
$aboutJs = ConvertTo-Json -Compress -InputObject @{ app = "Pontix"; version = ([regex]::Match([IO.File]::ReadAllText((Join-Path $root "version.py")), 'VERSION = "([^"]+)"').Groups[1].Value); repo_url = "https://github.com/Mithrandler/pontix"; data_dir = "C:\Pontix\Pontix-date"; license = [IO.File]::ReadAllText((Join-Path $root "LICENSE")); notice = [IO.File]::ReadAllText((Join-Path $root "NOTICE")) }
$mock = @"
<script>
const DATA = $json;
DATA.state.lang = DATA.settings.lang = "$Lang";
try { localStorage.setItem("pontix.lang", "$Lang"); } catch (e) {}
if ($nameJs) DATA.state.employee = $nameJs;
if ("$St" === "REST") { Object.assign(DATA.state, {status:"REST", label: DATA.state.lang==="en" ? "ON BREAK" : "PAUZĂ", next_label: DATA.state.lang==="en" ? "Start work" : "Începe lucrul", rested_s: 612}); }
if ("$St" === "CD") DATA.state.cooldown_s = 102;
if ("$St" === "OVER" || "$St" === "OVERL" || "$St" === "OVERR") { const t = DATA.state.today_target_s || DATA.state.target_s || 28800; DATA.state.worked_s = t + ("$St" === "OVERL" ? 8100 : 125); }
if ("$St" === "OVERR") Object.assign(DATA.state, {status:"REST", label: DATA.state.lang==="en" ? "ON BREAK" : "PAUZĂ"});
if ("$St" === "NONE") Object.assign(DATA.state, {status: null, label: DATA.state.lang==="en" ? "Outside working hours" : "În afara programului"});
window.pywebview = { api: new Proxy({
  state: async()=>DATA.state, month: async()=>DATA.month, dashboard: async()=>DATA.dashboard, settings: async()=>DATA.settings,
  year: async()=>DATA.year, day: async(i)=>(DATA.days && DATA.days[i]) || DATA.day, prior_list: async()=>DATA.prior, prior_suggest: async()=>({ok:true,target_min:8160}),
  toggle: async()=>({ok:true,state:DATA.state}),
  set_lang: async(c)=>{ if (!['ro','en'].includes(c)) return {ok:false,error:'?'}; DATA.state.lang = DATA.settings.lang = c; return {ok:true,lang:c,state:DATA.state}; },
  update_status: async()=>DATA.update, update_check_now: async()=>DATA.update,
  update_apply_now: async()=>({ok:true}), about: async()=>($aboutJs), }, { get: (t, k) => t[k] || (async()=>({ok:true})) }) };
window.addEventListener('load', ()=>{ setTimeout(()=>{ window.dispatchEvent(new Event('pywebviewready')); setTimeout(()=>{
  const r = decodeURIComponent(location.hash.slice(1));
  const day = $dayJs; if (day && window.P) { P.sel = day; P.period = { y: +day.slice(0, 4), m: +day.slice(5, 7) }; }
  const clk = $(ConvertTo-Json -Compress -InputObject $Click); if (clk) setTimeout(()=>{ const b = document.querySelector(clk); if (b) b.click(); }, 600);
  if (window.__goto) window.__goto(r); else if (['cal','yr','sum','set'].includes(r) && window.setView) setView(r);
}, 900); }, 50); });
</script>
"@
if ($Check) { $mock += @"
<script>
window.addEventListener('load', ()=>{ setTimeout(()=>{
  const bad = [], name = e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + (e.className && typeof e.className === 'string' ? '.' + e.className.trim().split(/\s+/).join('.') : '');
  for (const e of document.querySelectorAll('body *')) {
    if (e.closest('[hidden], .setup, #tip, .toast, svg, [data-scroll-ok]') || e.tagName === 'TEXTAREA' || e.offsetParent === null) continue;   // data-scroll-ok = excepție aprobată (lista de pontări din panoul zilei)
    const cs = getComputedStyle(e);
    if (e.scrollHeight > e.clientHeight + 2 && cs.overflowY !== 'visible') bad.push(name(e) + ' ' + e.scrollHeight + '>' + e.clientHeight);
  }
  // pe orizontală: conținut mai lat decât cutia (scroll / ellipsis); data-wide-ok = cutia are voie (ex. panoul zilei ascuns în afara ei)
  for (const e of document.querySelectorAll('body *')) {
    if (e.closest('[hidden], .setup, #tip, .toast, svg, [data-scroll-ok], [data-clip-ok]') || /^(TEXTAREA|INPUT|SELECT)$/.test(e.tagName) || e.offsetParent === null) continue;
    const cs = getComputedStyle(e);
    if (e.scrollWidth > e.clientWidth + 1 && cs.overflowX !== 'visible' && e.clientWidth > 0 && !e.hasAttribute('data-wide-ok')) bad.push('lat: ' + name(e) + ' ' + e.scrollWidth + '>' + e.clientWidth);
  }
  // text tăiat de un strămoș cu overflow ascuns, sau ieșit din fereastră
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), rg = document.createRange();
  for (let n = tw.nextNode(); n; n = tw.nextNode()) {
    const txt = n.nodeValue.trim(), pe = n.parentElement;
    if (!txt || !pe || pe.offsetParent === null || pe.closest('[hidden], .setup, #tip, .toast, svg, script, style, pre, [data-scroll-ok], [data-clip-ok]')) continue;
    const ps = getComputedStyle(pe); if (ps.visibility === 'hidden' || +ps.opacity === 0) continue;
    rg.selectNodeContents(n); const r = rg.getBoundingClientRect(); if (!r.width || !r.height) continue;
    const lbl = '"' + txt.slice(0, 24) + '" in ' + name(pe);
    if (r.right > innerWidth + 1 || r.left < -1) { bad.push('afara: ' + lbl); continue; }
    for (let a = pe; a && a !== document.body; a = a.parentElement) {
      const as = getComputedStyle(a); if (as.overflowX === 'visible' && as.overflowY === 'visible') continue;
      if (a.closest('[data-scroll-ok]')) break;
      const b = a.getBoundingClientRect();
      if (r.right > b.right + 1.5 || r.left < b.left - 1.5 || r.bottom > b.bottom + 1.5 || r.top < b.top - 1.5) { bad.push('taiat: ' + lbl + ' de ' + name(a)); break; }
    }
  }
  // panoul zilei peste jumătate de calendar în fereastra îngustă (decis 16.12: sub 1000 px ocupă toată zona, cu „Înapoi”)
  const det = document.querySelector('.detail.open');
  if (det && !det.closest('.is-day') && innerWidth < 1000 && det.offsetWidth < det.parentElement.clientWidth * 0.95) bad.push('panou-zi peste calendar: ' + det.offsetWidth + ' din ' + det.parentElement.clientWidth);
  if (document.documentElement.scrollHeight > innerHeight + 2) bad.push('document ' + document.documentElement.scrollHeight + '>' + innerHeight);
  const uniq = [...new Set(bad)]; bad.length = 0; bad.push(...uniq.slice(0, 30));
  if (bad.length) bad.push('(viewport ' + innerWidth + 'x' + innerHeight + ')');
  const p = document.createElement('pre'); p.id = '__ovf'; p.textContent = bad.length ? bad.join('\n') : 'OK'; document.body.appendChild(p);
}, 2500); });
</script>
"@ }
$freeze = if ($Animations) { "" } else { "<style>*{animation:none!important;transition:none!important}</style>" }
$html = $html -replace "<head>", "<head><base href=`"$base`">"
$html = $html.Replace("</head>", "$freeze</head>").Replace("</body>", "$mock</body>")
$mockHtml = Join-Path $mockDir ("mock-" + [IO.Path]::GetFileNameWithoutExtension($Out) + ".html")   # unic per captură (rulări în paralel)
[IO.File]::WriteAllText($mockHtml, $html, $enc)
$edge = @("C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", "C:\Program Files\Microsoft\Edge\Application\msedge.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $edge) { throw "Edge nu a fost găsit" }
$url = "file:///" + $mockHtml.Replace("\", "/") + "#" + [uri]::EscapeDataString($Route)
if ($Check) {
  $ErrorActionPreference = "Continue"
  # în modul --dump-dom fereastra headless are „chrome” (24×92 px); mărim fereastra ca viewport-ul să fie exact -Size
  $wh = $Size.Split(","); $win = "$([int]$wh[0] + 24),$([int]$wh[1] + 92)"
  $dom = & $edge --headless=new --disable-gpu --hide-scrollbars --window-size=$win --virtual-time-budget=8000 --dump-dom $url 2>$null | Out-String
  Remove-Item $mockHtml -ErrorAction SilentlyContinue
  $m = [regex]::Match($dom, '<pre id="__ovf">([\s\S]*?)</pre>')
  $r = if ($m.Success) { [Net.WebUtility]::HtmlDecode($m.Groups[1].Value).Trim() } else { "EROARE: verificarea nu a rulat" }
  if ($r -eq "OK") { "OK      $Route $Size" } else { "DEPASESTE $Route $Size`n  " + ($r -replace "`n", "`n  ") }
  exit 0
}
if (Test-Path $Out) { Remove-Item $Out -Force }
$ErrorActionPreference = "Continue"      # Edge scrie mesajul „bytes written" pe stderr
& $edge --headless=new --disable-gpu --hide-scrollbars --window-size=$Size --virtual-time-budget=6000 "--screenshot=$Out" $url 2>$null | Out-Null
Remove-Item $mockHtml -ErrorAction SilentlyContinue
$ErrorActionPreference = "Stop"
if (-not (Test-Path $Out)) { throw "Captura nu s-a făcut" }
"OK: $Out"
