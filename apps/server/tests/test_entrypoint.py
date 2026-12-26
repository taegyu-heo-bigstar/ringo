"""Check that startup and readiness use the same identity boundary."""
import importlib.util
from pathlib import Path
from unittest.mock import MagicMock
from dataclasses import replace

import pytest

from snr_server.settings import Settings


@pytest.fixture
def entrypoint(monkeypatch):
    # Both the checkout and the test image contain the deployment entry point.
    source = next(path for parent in Path(__file__).resolve().parents
                  if (path := parent / "deployment/docker/entrypoint.py").is_file())
    spec = importlib.util.spec_from_file_location("entrypoint", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.sys, "argv", [str(source)])
    monkeypatch.setattr(module, "request", lambda url: {"items": []})
    monkeypatch.setattr(module.os, "execv", MagicMock())
    return module


@pytest.mark.parametrize("local", [False, True])
def test_matching_transports(entrypoint, monkeypatch, local):
    settings = Settings(local_dev=local, owner_login="fixture@example.invalid",
                        public_origin="https://fixture.example.invalid")
    if not local:
        settings = replace(settings, crypto_mode="REQUIRED", crypto_experimental=True,
                           hls_protocol="HLS", hls_cdn_secret="ab"*32)
    monkeypatch.setattr(Settings, "from_env", lambda: settings)
    monkeypatch.delenv("SNR_WATARI", raising=False)
    tcp, private = MagicMock(), MagicMock()
    monkeypatch.setattr(entrypoint.http.client, "HTTPConnection", tcp)
    monkeypatch.setattr(entrypoint, "ServeConnection", private)
    chosen, other = (tcp, private) if local else (private, tcp)
    response = chosen.return_value.getresponse.return_value
    response.status = 200
    response.read.return_value = b'{"status":"ok"}'
    entrypoint.main()
    args = entrypoint.os.execv.call_args.args[1]
    assert "--no-proxy-headers" in args
    assert ("--host" in args) == local and ("--uds" in args) != local
    assert ("127.0.0.1" if local else entrypoint.API_SOCKET) in args
    assert entrypoint.health()
    headers = {} if local else {"Tailscale-User-Login": settings.owner_login}
    chosen.return_value.request.assert_called_once_with("GET", "/api/v1/health", headers=headers)
    response.status = 403
    assert not entrypoint.health()
    chosen.return_value.request.side_effect = ConnectionRefusedError
    assert not entrypoint.health()
    other.assert_not_called()


@pytest.mark.parametrize("local, port", [(True, 0), (False, 18554)])
def test_watari_rejects_incompatible_modes(entrypoint, monkeypatch, local, port):
    settings = Settings(local_dev=local, host_rtsp_port=port, owner_login="fixture@example.invalid",
                        public_origin="https://fixture.example.invalid")
    if not local:
        settings = replace(settings, crypto_mode="REQUIRED", crypto_experimental=True,
                           hls_protocol="HLS", hls_cdn_secret="ab"*32)
    monkeypatch.setattr(Settings, "from_env", lambda: settings)
    monkeypatch.setenv("SNR_WATARI", "1")
    with pytest.raises(SystemExit, match="Watari"):
        entrypoint.main()
    entrypoint.os.execv.assert_not_called()


def test_remote_off_cannot_start_or_report_ready(entrypoint, monkeypatch):
    settings = Settings(owner_login="fixture@example.invalid", public_origin="https://fixture.example.invalid")
    monkeypatch.setattr(Settings, "from_env", lambda: settings)
    with pytest.raises(ValueError, match="Remote mode requires device authentication"):
        entrypoint.main()
    assert not entrypoint.health()
    entrypoint.os.execv.assert_not_called()
