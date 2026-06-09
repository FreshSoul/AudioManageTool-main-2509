
import tkinter as tk
from tkinter import ttk
from pathlib import Path
import logging

from app.audio.preview_player import PreviewPlayer
from app.ui.theme import configure_styles
from app.ui.dnd import DND_AVAILABLE, TkinterDnD
from app.ui.library_view import LibraryMixin
from app.ui.search_view import SearchMixin
from app.ui.preview_view import PreviewMixin
from app.ui.results_view import ResultsMixin
from app.ui.settings_view import SettingsMixin
from app import paths

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def _resource_path(rel: str) -> str:
    """兼容 PyInstaller 一体包的资源路径"""
    return str(paths.resource_path(rel))


class SoundSearchApp(LibraryMixin, SearchMixin, PreviewMixin, ResultsMixin, SettingsMixin):
    PROJECT_ROOT = paths.project_root()
    LIBRARY_PATHS_FILE = str(PROJECT_ROOT / "library_paths.json")
    SOUND_KEYWORDS_FILE = str(PROJECT_ROOT / "sound_keywords.json")

    def __init__(self, root):
        self.root = root
        self.root.title("🎮 All For Audio 🎮")
        self.root.state('zoomed')
        self.root.minsize(1024, 700)


        self.preview_player = PreviewPlayer()
        self._preview_timer_id = None
        self._waveform_cache = {}

        self._wave_cache_dir = self.PROJECT_ROOT / ".wave_cache"
        self._wave_cache_dir.mkdir(exist_ok=True)

        # 配置主题色
        self.setup_theme()

        self.dnd_available = DND_AVAILABLE

        # 初始化管理器
        self.manager = None
        self.managers = []
        self.manager_by_path = {}
        self.current_library_path = ""

        # 状态变量
        self.is_indexing = False

        # 创建界面
        self.create_widgets()
        self.setup_layout()

        self.root.bind_all('<space>', self._on_space_global)
        # 启动时自动加载所有音效库
        self.load_all_libraries_on_startup()

        try:
            # 任务栏图标（调试运行时可能需要 .ico）
            ico = _resource_path('Dog.ico')
            if Path(ico).exists():
                root.iconbitmap(ico)
        except Exception:
            pass
        try:
            # 窗口左上角小图标（png 更清晰）
            png = _resource_path('Dog.png')
            if Path(png).exists():
                root.iconphoto(True, tk.PhotoImage(file=png))
        except Exception:
            pass
        self.root.after(0, self._refresh_library_listbox_styles)

    def setup_theme(self):
        """设置主题样式"""
        # 统一使用 theme.py 中的苹果风格主题
        self.style, self.theme = configure_styles()
        self.colors = self.theme.COLORS
        self.root.configure(bg=self.colors['background'])

    def create_widgets(self):
        """创建所有界面组件"""
        # 主容器
        self.main_container = ttk.Frame(self.root)
        self.main_container.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        # 标题栏
        self.create_header()

        # 主要内容区域
        self.create_main_content()

        # 状态栏
        self.create_status_bar()

    def create_main_content(self):
        """创建主要内容区域"""
        # 使用PanedWindow实现可调整的分割
        self.main_paned = ttk.PanedWindow(self.main_container, orient=tk.HORIZONTAL)
        self.main_paned.pack(fill=tk.BOTH, expand=True)

        # 左侧面板 - 库管理和搜索
        self.left_panel = ttk.Frame(self.main_paned, style='Card.TFrame')
        self.main_paned.add(self.left_panel, weight=1)

        # 右侧面板 - 搜索结果
        self.right_panel = ttk.Frame(self.main_paned, style='Card.TFrame')
        self.main_paned.add(self.right_panel, weight=2)

        self.create_left_panel()
        self.create_right_panel()

    def create_status_bar(self):
        """创建状态栏"""
        status_frame = ttk.Frame(self.main_container, relief='solid', borderwidth=1)
        status_frame.pack(fill=tk.X, pady=(15, 0))

        self.status_var = tk.StringVar(value="就绪")
        status_label = ttk.Label(status_frame, textvariable=self.status_var,
                               font=("Segoe UI", 9),
                               foreground=self.colors['text_secondary'],
                               padding=5)
        status_label.pack(side=tk.LEFT)

        # 版本信息
        version_label = ttk.Label(status_frame, text="v2.0.0",
                                font=("Segoe UI", 9),
                                foreground=self.colors['text_secondary'],
                                padding=5)
        version_label.pack(side=tk.RIGHT)

    def setup_layout(self):
        """设置布局"""
        # 配置权重
        self.main_container.columnconfigure(0, weight=1)
        self.main_container.rowconfigure(1, weight=1)

    # 全局空格键：播放/暂停（忽略输入框/文本/下拉等）
    def _on_space_global(self, event):
        w = self.root.focus_get()
        if not w:
            self.toggle_play_pause()
            return "break"
        cls = str(w.winfo_class())
        # 在这些控件里不拦截空格（输入时要用）
        ignore_classes = {"Entry", "TEntry", "Text", "Spinbox", "TSpinbox", "Combobox", "TCombobox"}
        if cls in ignore_classes:
            return
        # 其他控件统一作为播放/暂停
        self.toggle_play_pause()
        return "break"

    def _neutralize_space_on_widget(self, widget):
        # 屏蔽 Space/Enter，避免按钮/勾选框获得焦点后劫持空格
        try:
            widget.bind('<Key-space>', lambda e: 'break')
            widget.bind('<Key-Return>', lambda e: 'break')
            widget.configure(takefocus=False)
        except Exception:
            pass

    def _focus_results(self):
        try:
            self.results_tree.focus_set()
        except Exception:
            pass

    def set_status(self, message):
        """设置状态栏消息"""
        self.status_var.set(message)
        self.root.update_idletasks()

    def run(self):
        """运行应用"""
        self.root.mainloop()


def main():
    """主函数"""
    # 使用支持拖拽的根窗口（如果可用）
    if DND_AVAILABLE:
        root = TkinterDnD.Tk()
    else:
        root = tk.Tk()
    app = SoundSearchApp(root)
    app.run()


if __name__ == "__main__":
    main()
