import tkinter as tk
from tkinter import ttk


class Theme:
    """现代 UI 主题配置（偏苹果清爽风格）"""

    # 颜色方案（参考 macOS / iOS 的清爽灰 + 蓝色主色）
    COLORS = {
        'primary': "#79b8f8",          # 主色调 - 蓝色按钮
        'primary_light': '#4ca2ff',
        'primary_dark': '#0060df',

        'success': '#34c759',
        'warning': '#ff9f0a',
        'error':   '#ff3b30',

        'background':    '#f5f5f7',    # 整体背景（淡灰）
        'surface':       '#ffffff',    # 卡片/面板
        'surface_alt':   "#727291",    # 次级面板（侧边栏等）

        'text_primary':   '#111827',   # 主文字
        'text_secondary': '#6b7280',   # 次级文字
        'text_muted':     '#9ca3af',

        'border':         '#d0d3e2',   # 普通边框
        'border_subtle':  "#CECED1",   # 轻度分割线
        'focus':          "#74b9ff",   # 焦点高亮
        'hover':          "#d5e2fc",   # 悬停
        'selected':       '#e5efff',   # 选中背景

        'header_bg':      '#f9fafb',   # 标题 / 表头
        'shadow_soft':    '#d0d3e2',   # 轻微阴影视觉
    }

    # 字体配置（Windows 上用 Segoe UI，接近 SF Pro）
    FONTS = {
        'title':      ('Segoe UI', 20, 'bold'),
        'heading':    ('Segoe UI', 16, 'bold'),
        'subheading': ('Segoe UI', 13, 'bold'),
        'body':       ('Segoe UI', 11),
        'small':      ('Segoe UI', 10),
        'monospace':  ('Cascadia Code', 10),
    }

    # 圆角配置（逻辑上的，实际由布局/图片实现；这里用于留配）
    RADIUS = {
        'small': 6,
        'medium': 8,
        'large': 12,
    }


def configure_styles():
    """配置 ttk 样式（偏苹果风格）"""
    style = ttk.Style()

    # 统一使用较扁平的 'clam' 主题，更容易自定义成苹果风
    try:
        style.theme_use('clam')
    except Exception:
        try:
            style.theme_use('vista')
        except Exception:
            pass

    theme = Theme()
    c = theme.COLORS
    f = theme.FONTS

    # 全局默认
    style.configure(
        '.',
        background=c['background'],
        foreground=c['text_primary'],
        font=f['body']
    )

    # ----------------- Frame / 容器 -----------------
    style.configure(
        'TFrame',
        background=c['background'],
        borderwidth=0,
        relief='flat',
    )

    # 卡片面板（淡阴影 + 白底）
    style.configure(
        'Card.TFrame',
        background=c['surface'],
        borderwidth=1,
        relief='flat',
        bordercolor=c['border_subtle'],
        padding=(14, 12)
    )

    # 顶部工具栏 / 标题栏
    style.configure(
        'Toolbar.TFrame',
        background=c['header_bg'],
        borderwidth=0,
        relief='flat',
        padding=(10, 8)
    )

    # 侧边栏
    style.configure(
        'Sidebar.TFrame',
        background=c['surface_alt'],
        borderwidth=0,
        relief='flat',
        padding=(8, 8)
    )

    # ----------------- Label -----------------
    style.configure(
        'TLabel',
        background=c['background'],
        foreground=c['text_primary'],
        font=f['body']
    )

    style.configure(
        'Title.TLabel',
        background=c['background'],
        foreground=c['text_primary'],
        font=f['title']
    )

    style.configure(
        'Heading.TLabel',
        background=c['background'],
        foreground=c['text_primary'],
        font=f['heading']
    )

    style.configure(
        'Subheading.TLabel',
        background=c['background'],
        foreground=c['text_secondary'],
        font=f['subheading']
    )

    # 标签小圆角块（比如分类 / Tag 显示）
    style.configure(
        'Tag.TLabel',
        background=c['surface_alt'],
        foreground=c['text_secondary'],
        padding=(8, 2),
        font=f['small']
    )

    # ----------------- Button -----------------
    # 通用按钮：浅灰背景 + 细边框
    style.configure(
        'TButton',
        background=c['surface'],
        foreground=c['text_primary'],
        relief='flat',
        padding=(14, 6),
        borderwidth=1,
        bordercolor=c['border_subtle'],
        focusthickness=1,
        focuscolor=c['focus']
    )
    style.map(
        'TButton',
        background=[
            ('active', c['hover']),
            ('pressed', c['border_subtle']),
        ],
        foreground=[
            ('disabled', c['text_muted']),
        ]
    )

    # 主要操作按钮：蓝色实心
    style.configure(
        'Accent.TButton',
        background=c['primary'],
        foreground='#ffffff',
        relief='flat',
        padding=(18, 8),
        borderwidth=0,
        focusthickness=2,
        focuscolor=c['focus']
    )
    style.map(
        'Accent.TButton',
        background=[
            ('active', c['primary_light']),
            ('pressed', c['primary_dark']),
            ('disabled', '#c4ddff'),
        ],
        foreground=[
            ('disabled', '#f4f4f4'),
        ]
    )

    # 次要操作按钮：描边样式
    style.configure(
        'Secondary.TButton',
        background=c['surface'],
        foreground=c['text_secondary'],
        relief='flat',
        padding=(14, 6),
        borderwidth=1,
        bordercolor=c['border'],
        focusthickness=1,
        focuscolor=c['focus']
    )

    # ----------------- Entry / Combobox -----------------
    style.configure(
        'TEntry',
        fieldbackground=c['surface'],
        foreground=c['text_primary'],
        borderwidth=1,
        relief='flat',
        bordercolor=c['border_subtle'],
        padding=6,
        insertcolor=c['text_primary']
    )
    style.map(
        'TEntry',
        fieldbackground=[('readonly', c['surface'])],
        bordercolor=[
            ('focus', c['focus']),
            ('!focus', c['border_subtle']),
        ]
    )

    # 搜索框：更圆、更浅背景
    style.configure(
        'Search.TEntry',
        fieldbackground=c['surface_alt'],
        foreground=c['text_primary'],
        borderwidth=0,
        relief='flat',
        padding=(10, 6),
        insertcolor=c['text_primary']
    )

    style.configure(
        'TCombobox',
        fieldbackground=c['surface'],
        background=c['surface'],
        foreground=c['text_primary'],
        borderwidth=1,
        relief='flat',
        bordercolor=c['border_subtle'],
        padding=6
    )
    style.map(
        'TCombobox',
        fieldbackground=[
            ('readonly', c['surface']),
            ('focus', c['surface']),
        ],
        bordercolor=[
            ('focus', c['focus']),
            ('!focus', c['border_subtle']),
        ]
    )

    # ----------------- Treeview -----------------
    style.configure(
        'Treeview',
        background=c['surface'],
        fieldbackground=c['surface'],
        foreground=c['text_primary'],
        rowheight=32,  # 增加行高，提供类似 Finder 的呼吸感
        borderwidth=0,
        relief='flat',
        font=f['body']
    )
    style.map(
        'Treeview',
        background=[
            ('selected', c['selected']),
        ],
        foreground=[
            ('selected', c['primary_dark']), # 选中文字变深蓝
        ]
    )

    style.configure(
        'Treeview.Heading',
        background=c['surface'], # 表头背景与卡片一致
        foreground=c['text_secondary'],
        borderwidth=0,
        relief='flat',
        font=('Segoe UI', 10, 'bold'),
        padding=(10, 8)
    )
    style.map(
        'Treeview.Heading',
        background=[('active', c['surface_alt'])] # 悬停微变
    )
    
    # ----------------- LabelFrame -----------------
    style.configure(
        'TLabelframe',
        background=c['surface'],
        bordercolor=c['border_subtle'],
        borderwidth=1,
        relief='solid'
    )
    style.configure(
        'TLabelframe.Label',
        background=c['surface'],
        foreground=c['text_primary'],
        font=f['subheading'],
        padding=(0, 5)
    )

    # ----------------- Progressbar -----------------
    style.configure(
        'Horizontal.TProgressbar',
        background=c['primary'],
        troughcolor=c['border_subtle'],
        borderwidth=0
    )

    style.configure(
        'Modern.Horizontal.TProgressbar',
        background=c['primary'],
        troughcolor=c['border_subtle'],
        borderwidth=0
    )

    return style, Theme()