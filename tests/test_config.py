import json

from screenshot_ocr import config


def _config_path(tmp_path):
    return tmp_path / "ScreenshotOCR" / "config.json"


def test_load_defaults_when_file_missing(tmp_path):
    assert config.load_config() == config.DEFAULT_CONFIG


def test_save_and_load_roundtrip(tmp_path):
    cfg = {
        "capture": "<ctrl>+<alt>+o",
        "model_tier": "tiny",
        "model_runtime": "onnxruntime-cpu",
    }
    config.save_config(cfg)

    path = _config_path(tmp_path)
    assert json.loads(path.read_text(encoding="utf-8")) == cfg
    assert config.load_config() == cfg


def test_invalid_values_fall_back_to_defaults(tmp_path):
    path = _config_path(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(
            {
                "capture": "<not-a-key>",
                "model_tier": "huge",
                "model_runtime": "unknown-runtime",
            }
        ),
        encoding="utf-8",
    )

    assert config.load_config() == config.DEFAULT_CONFIG


def test_partial_values_are_merged_with_defaults(tmp_path):
    path = _config_path(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(
            {
                "capture": "<ctrl>+<alt>+s",
                "model_tier": "invalid",
                "model_runtime": "onnxruntime-openvino",
            }
        ),
        encoding="utf-8",
    )

    cfg = config.load_config()
    assert cfg["capture"] == "<ctrl>+<alt>+s"
    assert cfg["model_tier"] == "small"
    assert cfg["model_runtime"] == "onnxruntime-openvino"


def test_unsafe_bare_hotkey_is_rejected(tmp_path):
    path = _config_path(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"capture": "s"}), encoding="utf-8")

    assert config.load_config()["capture"] == config.DEFAULT_CONFIG["capture"]


def test_legacy_quit_key_is_ignored(tmp_path):
    path = _config_path(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps({"capture": "<ctrl>+<alt>+s", "quit": "<alt>+q"}),
        encoding="utf-8",
    )

    cfg = config.load_config()
    assert "quit" not in cfg
    assert cfg["capture"] == "<ctrl>+<alt>+s"


def test_malformed_config_falls_back_to_defaults(tmp_path):
    path = _config_path(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text("{broken json", encoding="utf-8")

    assert config.load_config() == config.DEFAULT_CONFIG
