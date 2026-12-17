import json

import toast


def test_payload_escapes_plain_text():
    d = toast.payload("alert", "cup", "Pauză depășită", "+0:12", "a <b> & c")
    assert d["kind"] == "alert" and d["big"] == "+0:12"
    assert d["sub"] == "a &lt;b&gt; &amp; c"


def test_payload_keeps_prepared_html_and_unknown_kind():
    d = toast.payload("weird", "x", "L", sub="Ai <b>0:28</b>", sub_html=True)
    assert d["kind"] == "info" and d["sub"] == "Ai <b>0:28</b>"


def test_js_call_is_json():
    d = toast.payload("work", "bag", "Înapoi la lucru", "14:10", "Mai ai 3:49 · pleci la 16:56")
    js = toast.js_call(d)
    assert js.startswith("show(") and js.endswith(")")
    assert json.loads(js[5:-1]) == d


def test_win32_helpers_ignore_missing_window():
    assert toast.show_noactivate(0) is False
    toast.hide(0)
    toast.prepare(0)
