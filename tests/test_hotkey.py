"""Scurtătura globală: doar constantele/fabrica (nu înregistrăm scurtături reale în teste) și că NU ponteaz\u0103 singură."""
import hotkey


def test_default_combo_is_rare_three_modifiers():
    assert hotkey.DEFAULT_LABEL == "Ctrl+Alt+Shift+P"
    hk = hotkey.GlobalHotkey(lambda: None)
    assert hk.modifiers == hotkey.MOD_CONTROL | hotkey.MOD_ALT | hotkey.MOD_SHIFT
    assert hk.vk == hotkey.VK_P
    assert hk.registered is False


def test_callback_only_requests_confirmation():
    called = []
    hk = hotkey.GlobalHotkey(lambda: called.append(1))
    assert called == []          # nimic nu rulează până nu vine WM_HOTKEY; callback-ul doar cere confirmarea