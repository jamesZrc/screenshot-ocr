from PIL import Image

import pytest

from screenshot_ocr import ocr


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


def test_resolve_model_dirs_finds_local_models(tmp_path, monkeypatch):
    root = tmp_path / "official_models"
    det = root / "PP-OCRv6_small_det"
    rec = root / "PP-OCRv6_small_rec"
    det.mkdir(parents=True)
    rec.mkdir()
    monkeypatch.setattr(ocr.paths, "model_root_candidates", lambda: [root])

    assert ocr._resolve_model_dirs() == (str(det), str(rec))


def test_resolve_model_dirs_without_local_models(tmp_path, monkeypatch):
    monkeypatch.setattr(ocr.paths, "model_root_candidates", lambda: [tmp_path / "missing"])

    assert ocr._resolve_model_dirs() == (None, None)


def test_recognize_text_collects_dict_and_object_results(monkeypatch):
    fake = _FakeOCR(
        [
            {"rec_texts": ["第一行", "第二行"]},
            _FakeResult(["第三行"]),
            {},
        ]
    )
    monkeypatch.setattr(ocr, "_ocr_instance", fake)

    assert ocr.recognize_text(_image()) == ["第一行", "第二行", "第三行"]
    assert fake.shapes == [(12, 10, 3)]


def test_recognize_text_handles_empty_results(monkeypatch):
    fake = _FakeOCR([{"rec_texts": []}, {}])
    monkeypatch.setattr(ocr, "_ocr_instance", fake)

    assert ocr.recognize_text(_image()) == []


def test_get_ocr_without_dependency_raises(monkeypatch):
    monkeypatch.setattr(ocr, "PaddleOCR", None)
    monkeypatch.setattr(ocr, "_ocr_instance", None)

    with pytest.raises(RuntimeError, match="未安装 PaddleOCR"):
        ocr.get_ocr()
