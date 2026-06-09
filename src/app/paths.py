"""项目路径解析的单一来源。

历史上各模块用 `Path(__file__).resolve().parent.parent` 推算项目根目录，
文件一旦改变嵌套深度，这个相对推算就会失效。模块化后所有路径解析集中到此，
并同时兼容 PyInstaller 冻结态。
"""
import sys
from pathlib import Path


def project_root() -> Path:
    """仓库根目录（开发态）或 exe 所在目录（冻结态）。

    数据目录 chroma_db / library_paths.json / sound_keywords.json / .wave_cache
    均挂在此目录下。
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    # src/app/paths.py -> parent(app) -> parent(src) -> parent(repo root)
    return Path(__file__).resolve().parent.parent.parent


def resource_path(rel: str) -> Path:
    """打包资源（图标等）的路径，兼容 PyInstaller 的 _MEIPASS 解包目录。

    冻结态：资源被 spec 打到 _MEIPASS 根目录。
    开发态：资源与代码同放在 app 包目录下（src/app/）。
    """
    if getattr(sys, "_MEIPASS", None):
        return Path(sys._MEIPASS) / rel
    return Path(__file__).resolve().parent / rel
