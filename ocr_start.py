"""Windows 下用 pythonw 启动截图识别程序。"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main():
    script = Path(__file__).resolve().with_name("screen_shot.py")
    interpreter = Path(sys.executable)
    pythonw = interpreter.with_name("pythonw.exe")
    if pythonw.exists():
        interpreter = pythonw

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen([str(interpreter), str(script)], creationflags=creationflags)


if __name__ == "__main__":
    main()
