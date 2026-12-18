"""PaddleOCR 模型加载与图片识别。"""

from __future__ import annotations

import threading

import numpy as np

from . import paths
from .logger import log

try:
    from paddleocr import PaddleOCR
except ImportError:
    PaddleOCR = None

_DET_MODEL_NAME = "PP-OCRv6_small_det"
_REC_MODEL_NAME = "PP-OCRv6_small_rec"

_ocr_instance = None
_ocr_lock = threading.Lock()


def _resolve_model_dirs():
    for root in paths.model_root_candidates():
        det_dir = root / _DET_MODEL_NAME
        rec_dir = root / _REC_MODEL_NAME
        if det_dir.exists() and rec_dir.exists():
            log(f"使用本地模型目录: {root}")
            return str(det_dir), str(rec_dir)

    log("未发现本地 official_models，使用默认缓存模型目录。")
    return None, None


def get_ocr(status_cb=None):
    global _ocr_instance

    def report(msg):
        log(msg)
        if status_cb:
            status_cb(msg)

    if _ocr_instance is None:
        with _ocr_lock:
            if _ocr_instance is None:
                if PaddleOCR is None:
                    raise RuntimeError(
                        "未安装 PaddleOCR，请先执行: pip install paddlepaddle paddleocr"
                    )

                det_dir, rec_dir = _resolve_model_dirs()
                report("正在加载 OCR 模型 (PP-OCRv6_small / Paddle 引擎)...")

                kwargs = dict(
                    use_doc_orientation_classify=False,
                    use_doc_unwarping=False,
                    use_textline_orientation=False,
                    text_detection_model_name=_DET_MODEL_NAME,
                    text_recognition_model_name=_REC_MODEL_NAME,
                )
                if det_dir and rec_dir:
                    kwargs["text_detection_model_dir"] = det_dir
                    kwargs["text_recognition_model_dir"] = rec_dir

                _ocr_instance = PaddleOCR(**kwargs)
                report("OCR 模型加载完成。")

    return _ocr_instance


def recognize_text(image) -> list[str]:
    """返回按识别框顺序排列的文本行。"""
    ocr = get_ocr()
    img_arr = np.asarray(image.convert("RGB"))
    result = ocr.predict(img_arr)

    content: list[str] = []
    for res in result:
        texts = res.get("rec_texts") if isinstance(res, dict) else getattr(res, "rec_texts", None)
        if texts:
            content.extend(texts)
    return content
