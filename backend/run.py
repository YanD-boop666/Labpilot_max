"""LabPilot 单进程启动入口。

在任意目录执行都能正确加载 `app` 包（不依赖当前工作目录）：

    python backend/run.py

可用环境变量：
    LABPILOT_HOST     监听地址，默认 127.0.0.1
    LABPILOT_PORT     监听端口，默认 8000
    LABPILOT_RELOAD   设为 1 时开启代码热重载（开发用）
"""

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import uvicorn  # noqa: E402


def main() -> None:
    host = os.getenv("LABPILOT_HOST", "127.0.0.1")
    port = int(os.getenv("LABPILOT_PORT", "8000"))
    reload = os.getenv("LABPILOT_RELOAD", "0") == "1"
    print(f"LabPilot API -> http://{host}:{port}  (前端产物: {(BACKEND_DIR.parent / 'frontend' / 'dist')})")
    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=reload,
        reload_dirs=[str(BACKEND_DIR / "app")] if reload else None,
    )


if __name__ == "__main__":
    main()
