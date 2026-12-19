"""双击启动脚本的入口。只在本机提供 Web 服务。"""
import json
import os
import socket
import tempfile
import sys
import webbrowser
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))

# PyInstaller 运行时使用临时解包目录，开发环境使用项目根目录。
if getattr(sys, "frozen", False):
    RUNTIME_ROOT = Path(getattr(sys, "_MEIPASS", ROOT))
else:
    RUNTIME_ROOT = ROOT
def choose_data_dir() -> Path:
    """选择当前用户可写的本地目录，避免 EXE 因安装目录权限失败。"""
    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "JustiBot" / "data",
        Path(tempfile.gettempdir()) / "JustiBot" / "data",
        ROOT / "data",
    ]
    for candidate in candidates:
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / ".write-test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            return candidate
        except OSError:
            continue
    raise RuntimeError("没有找到可写的数据目录，请设置 JUSTIBOT_DATA")

os.environ.setdefault("JUSTIBOT_DATA", str(choose_data_dir()))
os.environ.setdefault("JUSTIBOT_FRONTEND", str(RUNTIME_ROOT / "frontend"))

try:
    import uvicorn
    from app.main import app
    from app.core.config import settings
except ImportError as err:
    sys.exit(f"请先安装项目依赖。请参照 README.md，执行 python -m pip install -r requirements.txt\n{err}")


class LocalServer(uvicorn.Server):
    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if self.started:
            webbrowser.open(f"http://127.0.0.1:{self.config.port}/")


def main():
    host = "127.0.0.1"
    port = 8776
    with socket.socket() as sock:
        try:
            sock.bind((host, port))
        except OSError:
            url = f"http://{host}:{port}/"
            try:
                with build_opener(ProxyHandler({})).open(url + "api/health", timeout=2) as resp:
                    health = json.load(resp)
                if health["app"] == settings.app_name and health["demo_only"] == settings.demo_only:
                    webbrowser.open(url)
                    return
            except (OSError, ValueError, KeyError, TypeError):
                pass
            sock.bind((host, 0))
            port = sock.getsockname()[1]
    print(f"案案通   http://{host}:{port}/   关闭此窗口或按 Ctrl+C 停止服务。")
    LocalServer(uvicorn.Config(app, host=host, port=port, log_level="info")).run()


if __name__ == "__main__":
    main()
