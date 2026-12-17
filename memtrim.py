"""Memorie mai puțină cât ferestrele stau ascunse (decis 17.12.2026: Pontix ~360 MB, din care ~280 MB WebView2).

low(w):    WebView2 primește MemoryUsageTargetLevel = Low (își eliberează memoria) și, dacă fereastra e ascunsă,
           e suspendat (pagina nu mai rulează; WebView2 o repornește singur când fereastra redevine vizibilă).
normal(w): pornește din nou pagina și revine la nivelul normal; se cheamă ÎNAINTE de afișare / evaluate_js.

Totul rulează pe firul ferestrei (Invoke). Orice eroare (WebView2 vechi, fereastră închisă) e ignorată:
în cel mai rău caz memoria rămâne ca înainte.
"""
from __future__ import annotations


def _run(window, fn) -> bool:
    try:
        form = window.native
        wv = form.browser.webview
        from System import Action          # pythonnet (adus de pywebview)

        def act():
            core = wv.CoreWebView2
            if core is not None:
                fn(core, wv)
        if form.InvokeRequired:
            form.Invoke(Action(act))
        else:
            act()
        return True
    except Exception:
        return False


def _controller(wv):
    """Controlerul intern al controlului WinForms (câmp privat): ascunderea formularului nu-i setează IsVisible,
    iar suspendarea cere IsVisible = False."""
    try:
        from System.Reflection import BindingFlags
        f = wv.GetType().GetField("_coreWebView2Controller", BindingFlags.NonPublic | BindingFlags.Instance)
        return f.GetValue(wv) if f is not None else None
    except Exception:
        return None


def low(window, suspend: bool = True) -> bool:
    def fn(core, wv):
        from Microsoft.Web.WebView2.Core import CoreWebView2MemoryUsageTargetLevel as L
        if suspend and not wv.Visible:     # suspendarea cere fereastra ascunsă
            ctl = _controller(wv)
            if ctl is not None:
                ctl.IsVisible = False
                core.TrySuspendAsync()
        core.MemoryUsageTargetLevel = L.Low
    return _run(window, fn)


def normal(window) -> bool:
    def fn(core, wv):
        from Microsoft.Web.WebView2.Core import CoreWebView2MemoryUsageTargetLevel as L
        ctl = _controller(wv)
        if ctl is not None and not ctl.IsVisible:
            ctl.IsVisible = True
        if core.IsSuspended:
            core.Resume()
        core.MemoryUsageTargetLevel = L.Normal
    return _run(window, fn)
