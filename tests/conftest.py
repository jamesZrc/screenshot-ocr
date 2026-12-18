import pytest


@pytest.fixture(autouse=True)
def isolated_localappdata(tmp_path, monkeypatch):
    """让配置和日志写入测试临时目录，避免污染真实用户目录。"""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
