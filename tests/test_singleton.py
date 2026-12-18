import os
import sys

from screenshot_ocr import singleton


def test_pid_file_roundtrip(tmp_path):
    pid_file = tmp_path / "instance.pid"
    singleton._write_pid_file(pid_file)

    assert pid_file.read_text(encoding="utf-8") == f"{os.getpid()}\n{sys.executable}\n"
    assert singleton._read_pid_file(pid_file) == (os.getpid(), sys.executable)


def test_read_pid_file_handles_missing_and_malformed(tmp_path):
    assert singleton._read_pid_file(tmp_path / "missing.pid") == (None, None)

    bad = tmp_path / "bad.pid"
    bad.write_text("not-a-pid\nsome-exe", encoding="utf-8")
    assert singleton._read_pid_file(bad) == (None, None)
