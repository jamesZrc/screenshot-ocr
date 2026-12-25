from PIL import Image

import pytest

from screenshot_ocr import ocr


@pytest.fixture(autouse=True)
def _paddle_platform_available(monkeypatch):
    # 这组测试模拟 Paddle 可用时的通用引擎选择逻辑；macOS Intel 上
    # _paddle_platform_reason() 会刻意返回不可用原因，这里不测试该平台限制。
    monkeypatch.setattr(ocr, "_paddle_platform_reason", lambda: "")


class _FakeResult:
    def __init__(self, texts):
        self.rec_texts = texts


class _FakeOCR:
    def __init__(self, result):
        self.result = result
        self.shapes = []

    def predict(self, image_array):
        self.shapes.append(image_array.shape)
        return self.result


def _image():
    return Image.new("RGB", (10, 12), (255, 255, 255))


def _write_files(path, names):
    path.mkdir(parents=True, exist_ok=True)
    for name in names:
        (path / name).write_text("x", encoding="utf-8")


def test_model_names_by_tier():
    assert ocr.model_names_by_tier("medium") == (
        "PP-OCRv6_medium_det",
        "PP-OCRv6_medium_rec",
    )
    assert ocr.model_names_by_tier("tiny") == (
        "PP-OCRv6_tiny_det",
        "PP-OCRv6_tiny_rec",
    )
    assert ocr.model_names_by_tier("unknown") == (
        "PP-OCRv6_small_det",
        "PP-OCRv6_small_rec",
    )


def test_resolve_paddle_model_dirs(tmp_path, monkeypatch):
    root = tmp_path / "official_models"
    det = root / "PP-OCRv6_small_det"
    rec = root / "PP-OCRv6_small_rec"
    _write_files(det, ["inference.json", "inference.pdiparams"])
    _write_files(rec, ["inference.json", "inference.pdiparams"])
    monkeypatch.setattr(ocr.paths, "model_root_candidates", lambda: [root])

    assert ocr.resolve_model_dirs("small", "paddle") == (str(det), str(rec))


def test_resolve_onnx_model_dirs(tmp_path, monkeypatch):
    root = tmp_path / "official_models"
    det = root / "PP-OCRv6_small_det_onnx"
    rec = root / "PP-OCRv6_small_rec_onnx"
    _write_files(det, ["inference.onnx"])
    _write_files(rec, ["inference.onnx"])
    monkeypatch.setattr(ocr.paths, "model_root_candidates", lambda: [root])

    assert ocr.resolve_model_dirs("small", "onnxruntime-cpu") == (str(det), str(rec))


def test_onnx_runtime_does_not_use_paddle_model_dirs(tmp_path, monkeypatch):
    root = tmp_path / "official_models"
    det = root / "PP-OCRv6_small_det"
    rec = root / "PP-OCRv6_small_rec"
    _write_files(det, ["inference.json", "inference.pdiparams"])
    _write_files(rec, ["inference.json", "inference.pdiparams"])
    monkeypatch.setattr(ocr.paths, "model_root_candidates", lambda: [root])

    assert ocr.resolve_model_dirs("small", "onnxruntime") == (None, None)


def test_paddle_runtime_does_not_use_onnx_only_model_dirs(tmp_path, monkeypatch):
    root = tmp_path / "official_models"
    det = root / "PP-OCRv6_small_det_onnx"
    rec = root / "PP-OCRv6_small_rec_onnx"
    _write_files(det, ["inference.onnx"])
    _write_files(rec, ["inference.onnx"])
    monkeypatch.setattr(ocr.paths, "model_root_candidates", lambda: [root])

    assert ocr.resolve_model_dirs("small", "paddle") == (None, None)


def test_resolve_model_dirs_without_local_models(tmp_path, monkeypatch):
    monkeypatch.setattr(ocr.paths, "model_root_candidates", lambda: [tmp_path / "missing"])

    assert ocr.resolve_model_dirs("small", "paddle") == (None, None)


def _runtime_map(monkeypatch, providers, *, paddle=True, openvino=True):
    monkeypatch.setattr(ocr, "available_onnx_providers", lambda: providers)
    monkeypatch.setattr(ocr, "PaddleOCR", object() if paddle else None)
    monkeypatch.setattr(ocr, "_openvino_runtime_available", lambda: openvino)
    return {opt["id"]: opt for opt in ocr.runtime_options()}


def test_runtime_options_without_onnxruntime(monkeypatch):
    opts = _runtime_map(monkeypatch, [])

    assert list(opts) == ["auto", "onnxruntime-openvino", "onnxruntime", "onnxruntime-cpu", "paddle"]
    assert opts["auto"]["available"] is True
    assert opts["paddle"]["available"] is True
    assert opts["onnxruntime-openvino"]["available"] is False
    assert opts["onnxruntime"]["available"] is False
    assert opts["onnxruntime-cpu"]["available"] is False


def test_runtime_options_with_openvino(monkeypatch):
    opts = _runtime_map(
        monkeypatch, ["OpenVINOExecutionProvider", "CPUExecutionProvider"]
    )

    assert opts["onnxruntime-openvino"]["available"] is True
    assert opts["onnxruntime"]["available"] is True
    assert opts["onnxruntime-cpu"]["available"] is True


def test_runtime_options_require_openvino_runtime(monkeypatch):
    opts = _runtime_map(
        monkeypatch,
        ["OpenVINOExecutionProvider", "CPUExecutionProvider"],
        openvino=False,
    )

    assert opts["onnxruntime-openvino"]["available"] is False
    assert "openvino" in opts["onnxruntime-openvino"]["reason"].lower()
    assert opts["onnxruntime"]["available"] is True
    assert opts["onnxruntime-cpu"]["available"] is True


def test_runtime_options_with_cpu_only_onnxruntime(monkeypatch):
    opts = _runtime_map(monkeypatch, ["CPUExecutionProvider"])

    assert opts["onnxruntime-openvino"]["available"] is False
    assert opts["onnxruntime"]["available"] is True
    assert opts["onnxruntime-cpu"]["available"] is True


def test_runtime_options_without_any_engine(monkeypatch):
    opts = _runtime_map(monkeypatch, [], paddle=False)

    assert opts["auto"]["available"] is False
    assert opts["paddle"]["available"] is False
    for runtime in ("onnxruntime-openvino", "onnxruntime", "onnxruntime-cpu"):
        assert opts[runtime]["available"] is False


def test_service_loads_and_recognizes(monkeypatch):
    fake = _FakeOCR(
        [
            {"rec_texts": ["第一行", "第二行"]},
            _FakeResult(["第三行"]),
            {},
        ]
    )
    result = ocr.LoadResult("small", "auto", "paddle", False)
    monkeypatch.setattr(ocr, "_load_engine", lambda tier, runtime, status_cb=None: (fake, result))

    service = ocr.OcrService()
    assert service.status() is None
    assert service.load("small", "auto") == result
    assert service.status() == result
    assert service.recognize(_image()) == ["第一行", "第二行", "第三行"]
    assert fake.shapes == [(12, 10, 3)]


def test_service_recognizes_empty_result(monkeypatch):
    fake = _FakeOCR([{"rec_texts": []}, {}])
    result = ocr.LoadResult("small", "auto", "paddle", False)
    monkeypatch.setattr(ocr, "_load_engine", lambda tier, runtime, status_cb=None: (fake, result))

    service = ocr.OcrService()
    service.load("small", "auto")
    assert service.recognize(_image()) == []


def test_service_requires_loaded_model(monkeypatch):
    service = ocr.OcrService()
    with pytest.raises(RuntimeError, match="尚未加载"):
        service.recognize(_image())


def test_service_keeps_old_model_when_reload_fails(monkeypatch):
    old = _FakeOCR([{"rec_texts": ["旧模型"]}])
    old_result = ocr.LoadResult("small", "paddle", "paddle", False)
    calls = []

    def fake_load_engine(tier, runtime, status_cb=None):
        calls.append((tier, runtime))
        if len(calls) == 1:
            return old, old_result
        raise RuntimeError("new model failed")

    monkeypatch.setattr(ocr, "_load_engine", fake_load_engine)

    service = ocr.OcrService()
    service.load("small", "paddle")
    with pytest.raises(RuntimeError, match="new model failed"):
        service.load("tiny", "onnxruntime")

    assert service.status() == old_result
    assert service.recognize(_image()) == ["旧模型"]
    assert calls == [("small", "paddle"), ("tiny", "onnxruntime")]


def test_load_engine_auto_uses_first_available_onnx_mode(monkeypatch):
    created = []

    def fake_create(tier, runtime, status_cb=None):
        created.append((tier, runtime))
        return object()

    monkeypatch.setattr(ocr, "available_onnx_providers", lambda: ["CPUExecutionProvider"])
    monkeypatch.setattr(ocr, "PaddleOCR", object())
    monkeypatch.setattr(ocr, "_create_ocr_instance", fake_create)
    monkeypatch.delenv("OCR_USE_ONNX_OPENVINO", raising=False)

    _, result = ocr._load_engine("tiny", "auto")

    assert created == [("tiny", "onnxruntime")]
    assert result.effective_runtime == "onnxruntime"
    assert result.requested_runtime == "auto"
    assert result.fallback is False


def test_load_engine_auto_prefers_openvino(monkeypatch):
    created = []

    def fake_create(tier, runtime, status_cb=None):
        created.append((tier, runtime))
        return object()

    monkeypatch.setattr(
        ocr,
        "available_onnx_providers",
        lambda: ["OpenVINOExecutionProvider", "CPUExecutionProvider"],
    )
    monkeypatch.setattr(ocr, "PaddleOCR", object())
    monkeypatch.setattr(ocr, "_create_ocr_instance", fake_create)
    monkeypatch.setattr(ocr, "_openvino_runtime_available", lambda: True)

    _, result = ocr._load_engine("small", "auto")

    assert created == [("small", "onnxruntime-openvino")]
    assert result.effective_runtime == "onnxruntime-openvino"


def test_load_engine_explicit_runtime_falls_back_to_paddle(monkeypatch):
    created = []
    messages = []

    def fake_create(tier, runtime, status_cb=None):
        created.append((tier, runtime))
        if runtime == "onnxruntime-openvino":
            raise RuntimeError("openvino init failed")
        return object()

    monkeypatch.setattr(
        ocr,
        "available_onnx_providers",
        lambda: ["OpenVINOExecutionProvider", "CPUExecutionProvider"],
    )
    monkeypatch.setattr(ocr, "PaddleOCR", object())
    monkeypatch.setattr(ocr, "_create_ocr_instance", fake_create)
    monkeypatch.setattr(ocr, "_openvino_runtime_available", lambda: True)

    _, result = ocr._load_engine(
        "small", "onnxruntime-openvino", status_cb=messages.append
    )

    assert created == [("small", "onnxruntime-openvino"), ("small", "paddle")]
    assert result.requested_runtime == "onnxruntime-openvino"
    assert result.effective_runtime == "paddle"
    assert result.fallback is True
    assert any("已回退" in msg for msg in messages)


def test_load_engine_legacy_env_forces_paddle_in_auto(monkeypatch):
    created = []

    def fake_create(tier, runtime, status_cb=None):
        created.append((tier, runtime))
        return object()

    monkeypatch.setattr(
        ocr,
        "available_onnx_providers",
        lambda: ["OpenVINOExecutionProvider", "CPUExecutionProvider"],
    )
    monkeypatch.setattr(ocr, "PaddleOCR", object())
    monkeypatch.setattr(ocr, "_create_ocr_instance", fake_create)
    monkeypatch.setenv("OCR_USE_ONNX_OPENVINO", "0")

    _, result = ocr._load_engine("small", "auto")

    assert created == [("small", "paddle")]
    assert result.effective_runtime == "paddle"


def test_load_engine_raises_when_no_engine_works(monkeypatch):
    monkeypatch.setattr(ocr, "available_onnx_providers", lambda: [])
    monkeypatch.setattr(ocr, "PaddleOCR", None)
    monkeypatch.setattr(ocr, "_PADDLE_IMPORT_ERROR", ImportError("dll load failed"))

    with pytest.raises(RuntimeError, match="没有可用的 OCR 运行方式"):
        ocr._load_engine("small", "paddle")


@pytest.mark.parametrize(
    ("runtime", "expect_engine", "expect_providers"),
    [
        ("onnxruntime-openvino", "onnxruntime", ["OpenVINOExecutionProvider", "CPUExecutionProvider"]),
        ("onnxruntime", "onnxruntime", None),
        ("onnxruntime-cpu", "onnxruntime", ["CPUExecutionProvider"]),
        ("paddle", None, None),
    ],
)
def test_create_ocr_instance_maps_runtime_to_engine(monkeypatch, runtime, expect_engine, expect_providers):
    captured = {}

    class FakePaddleOCR:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    monkeypatch.setattr(ocr, "PaddleOCR", FakePaddleOCR)
    monkeypatch.setattr(ocr, "resolve_model_dirs", lambda tier, runtime: (None, None))
    monkeypatch.setattr(ocr, "_openvino_runtime_available", lambda: True)
    monkeypatch.setenv("OCR_OV_DEVICE", "CPU")

    ocr._create_ocr_instance("small", runtime)

    assert captured.get("engine") == expect_engine
    if expect_providers is None:
        assert "engine_config" not in captured
    else:
        assert captured["engine_config"]["providers"] == expect_providers
        assert len(captured["engine_config"]["provider_options"]) == len(expect_providers)


def test_create_ocr_instance_paddle_missing_raises(monkeypatch):
    monkeypatch.setattr(ocr, "PaddleOCR", None)
    monkeypatch.setattr(ocr, "_PADDLE_IMPORT_ERROR", ImportError("dll load failed"))

    with pytest.raises(RuntimeError, match="PaddleOCR 不可用"):
        ocr._create_ocr_instance("small", "paddle")


def test_create_ocr_instance_openvino_runtime_missing_raises(monkeypatch):
    monkeypatch.setattr(ocr, "PaddleOCR", object())
    monkeypatch.setattr(ocr, "resolve_model_dirs", lambda tier, runtime: (None, None))
    monkeypatch.setattr(ocr, "_openvino_runtime_available", lambda: False)

    with pytest.raises(RuntimeError, match="OpenVINO 运行时"):
        ocr._create_ocr_instance("small", "onnxruntime-openvino")
