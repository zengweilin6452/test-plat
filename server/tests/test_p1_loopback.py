"""P1-03：服务绑定地址的回环约束（首期无登录认证，只允许本机访问）。

验收对应（任务书 P1-03）：
| 配置              | 预期 |
|-------------------|------|
| API = 127.0.0.1   | 允许 |
| API = localhost   | 允许 |
| API = 0.0.0.0     | 拒绝 |
| API = 局域网 IP   | 拒绝 |
| Web = 127.0.0.1   | 允许 |
| Web = 0.0.0.0     | 拒绝 |

后端、Vite 与 dev_up.ps1 都读取仓库根 config/platform.json；
每个入口仍独立执行 fail-closed 校验，避免启动脚本被绕过。
"""

from __future__ import annotations

import json

import pytest
from app.config import API_PREFIX, DEFAULT_HOST, LOOPBACK_HOSTS, REPO_ROOT, Settings, ensure_loopback_host
from pydantic import ValidationError

_ALLOWED = ["127.0.0.1", "localhost", "LocalHost", "::1", "[::1]"]
_REJECTED = [
    "0.0.0.0",
    "::",
    "192.168.1.10",
    "10.0.0.5",
    "172.16.0.9",
    "0.0.0.0:8000",
    "example.com",
    "",
]


@pytest.mark.parametrize("value", _ALLOWED)
def test_loopback_hosts_are_allowed(value: str):
    assert ensure_loopback_host(value) == value.strip("[]").lower()


@pytest.mark.parametrize("value", _REJECTED)
def test_non_loopback_hosts_are_rejected(value: str):
    with pytest.raises(ValueError, match="回环地址"):
        ensure_loopback_host(value)


def _settings_with_host(host: str) -> Settings:
    return Settings(host=host, _env_file=None)  # type: ignore[call-arg]


def test_settings_accept_loopback_api_host():
    for host in ("127.0.0.1", "localhost", "::1"):
        assert _settings_with_host(host).host in {"127.0.0.1", "localhost", "::1"}


def test_settings_reject_non_loopback_api_host():
    """API = 0.0.0.0 / 局域网 IP：配置层直接拒绝启动（应用自身保护）。"""
    for host in ("0.0.0.0", "192.168.1.10", "::"):
        with pytest.raises(ValidationError):
            _settings_with_host(host)


def test_shared_platform_config_is_the_single_source():
    shared = json.loads((REPO_ROOT / "config" / "platform.json").read_text(encoding="utf-8"))
    assert API_PREFIX == shared["api_prefix"]
    assert DEFAULT_HOST == shared["default_host"]
    assert LOOPBACK_HOSTS == frozenset(shared["loopback_hosts"])


def test_vite_and_dev_script_consume_the_shared_guard():
    """Web = 0.0.0.0 仍须被 Vite 和启动脚本拒绝，但白名单只定义一次。"""
    vite_config = (REPO_ROOT / "web" / "vite.config.ts").read_text(encoding="utf-8")
    assert "platform.json" in vite_config
    assert "platformConfig.loopback_hosts" in vite_config
    assert "platformConfig.default_host" in vite_config
    assert "apiProxyPrefix" in vite_config
    assert "assertLoopback" in vite_config
    assert "new Set(['127.0.0.1'" not in vite_config

    dev_up = (REPO_ROOT / "scripts" / "dev_up.ps1").read_text(encoding="utf-8")
    assert "config/platform.json" in dev_up
    assert "SharedPlatformConfig.loopback_hosts" in dev_up
    assert "SharedPlatformConfig.default_host" in dev_up
    assert "${Url}${ApiPrefix}/health" in dev_up
    assert "回环地址" in dev_up
    assert "@('127.0.0.1', 'localhost', '::1')" not in dev_up


def test_api_prefix_is_shared_by_server_and_browser():
    main = (REPO_ROOT / "server" / "app" / "main.py").read_text(encoding="utf-8")
    debug = (REPO_ROOT / "server" / "app" / "routers" / "debug.py").read_text(encoding="utf-8")
    runs = (REPO_ROOT / "server" / "app" / "routers" / "runs.py").read_text(encoding="utf-8")
    client = (REPO_ROOT / "web" / "src" / "api" / "client.ts").read_text(encoding="utf-8")
    endpoints = (REPO_ROOT / "web" / "src" / "api" / "endpoints.ts").read_text(encoding="utf-8")

    assert "API_PREFIX" in main and 'API_PREFIX = "/api/v1"' not in main
    assert "API_PREFIX" in debug and 'API_PREFIX = "/api/v1"' not in debug
    assert "API_PREFIX" in runs
    assert "platform.json" in client and "API_BASE = platformConfig.api_prefix" in client
    assert "API_BASE + '/ws/debug/'" in endpoints
