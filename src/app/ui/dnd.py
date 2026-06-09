"""tkinterdnd2 拖拽支持的探测单一来源。

tkinterdnd2 可能未安装，这里统一探测一次，向各 UI 模块导出
DND_FILES / TkinterDnD / DND_AVAILABLE，避免每个文件各写一份 try/except。
"""
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    DND_AVAILABLE = True
except Exception:
    DND_FILES, TkinterDnD, DND_AVAILABLE = None, None, False
