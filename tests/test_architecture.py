import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PACKAGE = REPO_ROOT / "screenshot_ocr"


def _imported_roots(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                roots.add(node.module.split(".")[0])
    return roots


def test_ocr_module_has_no_ui_or_clipboard_dependencies():
    roots = _imported_roots(PACKAGE / "ocr.py")
    assert not ({"tkinter", "pystray", "clipboard"} & roots)


def test_config_module_has_no_ui_dependency():
    assert "tkinter" not in _imported_roots(PACKAGE / "config.py")


def test_screen_module_has_no_tk_dependency():
    # DPI 感知必须在 Tk 创建窗口之前设置，所以屏幕工具模块不能依赖 tkinter。
    assert "tkinter" not in _imported_roots(PACKAGE / "screen.py")


def test_ui_modules_do_not_import_ocr():
    for path in sorted((PACKAGE / "ui").glob("*.py")):
        assert "ocr" not in _imported_roots(path), path.name
