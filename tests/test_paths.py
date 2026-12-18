import sys
from pathlib import Path

from screenshot_ocr import paths

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_app_root_is_repository_root():
    assert paths.app_root() == REPO_ROOT
    assert (paths.app_root() / "screen_shot.py").is_file()


def test_development_resource_candidates():
    assert paths.model_root_candidates() == [REPO_ROOT / "official_models"]
    assert paths.tray_icon_candidates() == [REPO_ROOT / "icon.ico"]


def test_frozen_resource_candidates(tmp_path, monkeypatch):
    mei = tmp_path / "_MEI"
    exe_dir = tmp_path / "exe"
    exe_dir.mkdir()

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(mei), raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_dir / "screen_shot.exe"))

    assert paths.app_root() == mei
    assert paths.model_root_candidates() == [
        mei / "official_models",
        exe_dir / "official_models",
    ]
    assert paths.tray_icon_candidates() == [mei / "icon.ico", exe_dir / "icon.ico"]


def test_app_data_files_are_created_under_localappdata(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    expected_dir = tmp_path / "ScreenshotOCR"

    assert paths.config_file_path() == expected_dir / "config.json"
    assert paths.pid_file_path() == expected_dir / "instance.pid"
    assert paths.log_file_path() == expected_dir / "app.log"
    assert expected_dir.is_dir()
