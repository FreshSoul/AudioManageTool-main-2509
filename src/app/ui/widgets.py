import tkinter as tk
from tkinter import ttk
from app.ui.theme import Theme

class ModernButton(ttk.Button):
    """现代风格按钮"""
    def __init__(self, parent, **kwargs):
        super().__init__(parent, style='Accent.TButton', **kwargs)

class IconButton(ttk.Frame):
    """图标按钮"""
    def __init__(self, parent, icon_text, text="", command=None, **kwargs):
        super().__init__(parent, **kwargs)
        self.command = command
        
        theme = Theme()
        
        self.button = ttk.Button(
            self, 
            text=f"{icon_text} {text}".strip(),
            command=self._on_click,
            style='Accent.TButton'
        )
        self.button.pack(fill=tk.BOTH, expand=True)
        
    def _on_click(self):
        if self.command:
            self.command()

class StatCard(ttk.Frame):
    """统计卡片"""
    def __init__(self, parent, title, value, icon="", **kwargs):
        super().__init__(parent, style='Card.TFrame', **kwargs)
        self.configure(padding=15)
        
        theme = Theme()
        
        # 图标和标题
        icon_frame = ttk.Frame(self)
        icon_frame.pack(fill=tk.X)
        
        if icon:
            icon_label = ttk.Label(icon_frame, text=icon, font=("Segoe UI Symbol", 16))
            icon_label.pack(side=tk.LEFT, padx=(0, 8))
        
        title_label = ttk.Label(icon_frame, text=title, style='Subheading.TLabel')
        title_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        # 数值
        value_label = ttk.Label(self, text=str(value), font=("Segoe UI", 20, "bold"), 
                               foreground=theme.COLORS['primary'])
        value_label.pack(fill=tk.X, pady=(8, 0))

class SearchBox(ttk.Frame):
    """搜索框组件"""
    def __init__(self, parent, placeholder="搜索...", on_search=None, **kwargs):
        super().__init__(parent, **kwargs)
        self.on_search = on_search
        
        theme = Theme()
        
        # 搜索图标和输入框
        self.entry = ttk.Entry(
            self, 
            style='Modern.TEntry',
            font=theme.FONTS['body']
        )
        self.entry.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))
        
        if placeholder:
            self.entry.insert(0, placeholder)
            self.entry.bind('<FocusIn>', self._clear_placeholder)
            self.entry.bind('<FocusOut>', self._restore_placeholder)
        
        self.search_btn = ModernButton(
            self, 
            text="🔍 搜索",
            command=self._perform_search
        )
        self.search_btn.pack(side=tk.RIGHT)
        
        # 绑定回车键
        self.entry.bind('<Return>', lambda e: self._perform_search())
        
    def _clear_placeholder(self, event):
        if self.entry.get() == "搜索...":
            self.entry.delete(0, tk.END)
            
    def _restore_placeholder(self, event):
        if not self.entry.get():
            self.entry.insert(0, "搜索...")
            
    def _perform_search(self):
        if self.on_search:
            self.on_search(self.entry.get())
            
    def get_value(self):
        value = self.entry.get()
        return value if value != "搜索..." else ""

class FileDropZone(ttk.Frame):
    """文件拖放区域"""
    def __init__(self, parent, on_file_select=None, **kwargs):
        super().__init__(parent, style='Card.TFrame', **kwargs)
        self.on_file_select = on_file_select
        self.configure(padding=20, relief='solid', borderwidth=2)
        
        theme = Theme()
        
        # 图标
        icon_label = ttk.Label(self, text="📁", font=("Segoe UI Symbol", 32))
        icon_label.pack(pady=(10, 5))
        
        # 标题
        title_label = ttk.Label(self, text="拖放音频文件或点击浏览", style='Heading.TLabel')
        title_label.pack(pady=5)
        
        # 描述
        desc_label = ttk.Label(self, text="支持 WAV, MP3, FLAC, AIFF, M4A, OGG 格式", 
                              style='Subheading.TLabel')
        desc_label.pack(pady=5)
        
        # 浏览按钮
        self.browse_btn = ModernButton(self, text="浏览文件", command=self._browse_file)
        self.browse_btn.pack(pady=10)
        
    def _browse_file(self):
        # 这里需要在实际使用时连接到文件浏览功能
        if self.on_file_select:
            self.on_file_select()