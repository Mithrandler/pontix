"""HTTPS cu certificatele din Windows (truststore): necesar când Norton/proxy re-semnează conexiunea.
Fără rețea: verifică doar că mecanismul se activează și că verificarea certificatelor rămâne pornită."""
import ssl

import controller


def test_use_os_certificates_activates_truststore():
    assert controller.use_os_certificates() is True
    assert controller.use_os_certificates() is True          # idempotent
    import truststore
    assert ssl.SSLContext is truststore.SSLContext            # requests/urllib3 folosesc acum depozitul Windows


def test_verification_stays_on():
    ctx = ssl.create_default_context()
    assert ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname
