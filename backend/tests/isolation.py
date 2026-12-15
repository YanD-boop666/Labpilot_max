"""测试隔离：不要让本机 backend/.env 里的本地模型配置进入测试进程。

否则单元测试会真的去请求 127.0.0.1:11434 的本机模型，既慢又依赖现场环境。
本模块必须在导入 `app.main`（会触发 load_dotenv）之前被导入。
"""

import os
from pathlib import Path

# 只允许云端 provider；本地 provider 因为 base_url 为空会被直接过滤掉
os.environ["AI_PROVIDER"] = "cloud"
os.environ["AI_LOCAL_BASE_URL"] = ""
os.environ["AI_LOCAL_TEXT_MODEL"] = ""
os.environ["AI_LOCAL_VISION_MODEL"] = ""

# 事件记录写到工作区内的临时库，避免测试污染真实数据（系统临时目录在部分环境不可写）
_test_db_dir = Path(__file__).resolve().parents[2] / ".labpilot-exec" / "test-db"
_test_db_dir.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("LABPILOT_DB", str(_test_db_dir / "events.db"))
