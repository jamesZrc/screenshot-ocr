import json

from screenshot_ocr import config


def _config_path(tmp_path):
    return tmp_path / "ScreenshotOCR" / "config.json"


def test_load_defaults_when_file_missing(tmp_path):
    assert config.load_config() == config.DEFAULT_CONFIG


def test_save_and_load_roundtrip(tmp_path):
    cfg = {"capture": "<ctrl>+<alt>+o", "quit": "<alt>+q"}
    config.save_config(cfg)

    path = _config_path(tmp_path)
    assert json.loads(path.read_text(encoding="utf-8")) == cfg
    assert config.load_config() == cfg


def test_invalid_values_fall_back_to_defaults(tmp_path):
    path = _config_path(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps({"capture": "<not-a-key>", "quit": 123}),
        encoding="utf-8",
    )

    assert config.load_config() == config.DEFAULT_CONFIG


def test_conflicting_hotkeys_reset_to_defaults(tmp_path):
    path = _config_path(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps({"capture": "<alt>+x", "quit": "<alt>+x"}),
        encoding="utf-8",
    )

    assert config.load_config() == config.DEFAULT_CONFIG


def test_malformed_config_falls_back_to_defaults(tmp_path):
    path = _config_path(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text("{broken json", encoding="utf-8")

    assert config.load_config() == config.DEFAULT_CONFIG
