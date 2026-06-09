"""SearchMixin：搜索界面与音频/文本检索逻辑。

仅作为方法容器，依赖 SoundSearchApp 提供的共享状态。不要单独实例化。
"""
import os
import logging
import threading

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from app.ui.dnd import DND_FILES

logger = logging.getLogger(__name__)


class SearchMixin:
    def create_search_widgets(self, parent):
        """创建搜索组件"""
        # 搜索类型标签页
        self.search_notebook = ttk.Notebook(parent)
        self.search_notebook.pack(fill=tk.BOTH, expand=True)

        # 音频搜索标签页
        self.audio_tab = ttk.Frame(self.search_notebook, padding=10)
        self.search_notebook.add(self.audio_tab, text="🎤 音频搜索")

        # 文本搜索标签页
        self.text_tab = ttk.Frame(self.search_notebook, padding=10)
        self.search_notebook.add(self.text_tab, text="🔍 文本搜索")

        self.create_audio_search_widgets(self.audio_tab)
        self.create_text_search_widgets(self.text_tab)

        # 搜索参数
        params_frame = ttk.Frame(parent)
        params_frame.pack(fill=tk.X, pady=(15, 0))

        # 使用 Grid 布局以适应不同宽度
        params_frame.columnconfigure(1, weight=1)
        params_frame.columnconfigure(3, weight=1)

        ttk.Label(params_frame, text="库范围:",
                font=("Segoe UI", 10, "bold"),
                foreground=self.colors['text_primary']).grid(row=0, column=0, padx=(0, 5), sticky="w")

        self.library_scope_var = tk.StringVar(value="当前库")
        self.library_scope_combo = ttk.Combobox(params_frame, textvariable=self.library_scope_var,
                                                state="readonly", width=10)
        self.library_scope_combo['values'] = ['当前库', '全部库']
        self.library_scope_combo.grid(row=0, column=1, padx=(0, 10), sticky="ew")
        self.library_scope_combo.bind("<<ComboboxSelected>>", self.on_library_scope_changed)

        ttk.Label(params_frame, text="分类:",
                font=("Segoe UI", 10, "bold"),
                foreground=self.colors['text_primary']).grid(row=0, column=2, padx=(0, 5), sticky="w")

        self.category_var = tk.StringVar(value="all")
        self.category_combo = ttk.Combobox(params_frame, textvariable=self.category_var,
                                        state="readonly", width=12)
        self.category_combo.grid(row=0, column=3, sticky="ew")

        ttk.Label(params_frame, text="结果数量:",
                font=("Segoe UI", 10, "bold"),
                foreground=self.colors['text_primary']).grid(row=1, column=0, padx=(0, 5), sticky="w", pady=(10, 0))

        self.top_k_var = tk.StringVar(value="20")
        self.top_k_spin = ttk.Spinbox(params_frame, from_=1, to=50,
                                    textvariable=self.top_k_var, width=8)
        self.top_k_spin.grid(row=1, column=1, sticky="w", pady=(10, 0))

        self.search_btn = ttk.Button(parent, text="🚀 开始搜索",
                                    style='Accent.TButton',
                                    command=self.perform_search)
        self.search_btn.pack(fill=tk.X, pady=(15, 0))
        self.on_library_scope_changed()

    def on_library_scope_changed(self, event=None):
        """库范围切换时刷新分类列表"""
        scope = self.library_scope_var.get()
        if scope == "全部库":
            # 聚合所有库的分类
            all_categories = set()
            for m in self.managers:
                all_categories.update(m.get_categories())
            self.category_combo['values'] = ['all'] + sorted(list(all_categories))
        else:
            # 当前库分类
            if self.manager:
                categories = self.manager.get_categories()
                self.category_combo['values'] = ['所有分类'] + categories
        self.update_statistics()
        self.update_categories()

    def create_audio_search_widgets(self, parent):
        """创建音频搜索组件"""
        # 文件选择区域
        file_frame = ttk.Frame(parent)
        file_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(file_frame, text="选择示例音频文件:",
                 font=("Segoe UI", 11, "bold"),
                 foreground=self.colors['text_primary']).pack(anchor=tk.W)

        audio_input_frame = ttk.Frame(file_frame)
        audio_input_frame.pack(fill=tk.X, pady=(5, 0))

        self.audio_path_var = tk.StringVar()
        self.audio_entry = ttk.Entry(audio_input_frame, textvariable=self.audio_path_var,
                                    font=("Segoe UI", 10))
        self.audio_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))

        if self.dnd_available:
            try:
                self.audio_entry.drop_target_register(DND_FILES)
                self.audio_entry.dnd_bind('<<Drop>>', self.on_audio_entry_drop)
            except Exception as e:
                logger.warning(f"音频拖拽初始化失败: {e}")

        self.audio_browse_btn = ttk.Button(audio_input_frame, text="浏览",
                                          style='Accent.TButton',
                                          command=self.browse_audio_file)
        self.audio_browse_btn.pack(side=tk.RIGHT)

        # 提示信息
        hint_label = ttk.Label(parent, text="提示: 选择要搜索相似音的音频文件",
                              font=("Segoe UI", 9),
                              foreground=self.colors['text_secondary'])
        hint_label.pack(anchor=tk.W)

    def on_audio_entry_drop(self, event):
        """拖拽文件到音频输入框"""
        try:
            # 使用 Tcl splitlist 可靠解析多文件与空格路径
            files = list(self.root.tk.splitlist(event.data))
        except Exception:
            files = [event.data]
        if not files:
            return
        file_path = files[0]
        if os.path.exists(file_path):
            self.audio_path_var.set(file_path)
            self.set_status(f"已拖拽示例音频: {os.path.basename(file_path)}")
        else:
            messagebox.showerror("错误", "拖拽的文件不存在")

    def create_text_search_widgets(self, parent):
        """创建文本搜索组件"""
        ttk.Label(parent, text="输入搜索关键词:",
                 font=("Segoe UI", 11, "bold"),
                 foreground=self.colors['text_primary']).pack(anchor=tk.W, pady=(0, 8))

        self.text_query_var = tk.StringVar()
        self.text_entry = ttk.Entry(parent, textvariable=self.text_query_var,
                                   font=("Segoe UI", 10))
        self.text_entry.pack(fill=tk.X, pady=(0, 10))
        self.text_entry.bind('<Return>', lambda e: self.perform_search())

        # 搜索建议
        suggestion_frame = ttk.Frame(parent)
        suggestion_frame.pack(fill=tk.X)

        ttk.Label(suggestion_frame, text="快速搜索:",
                 font=("Segoe UI", 10),
                 foreground=self.colors['text_secondary']).pack(anchor=tk.W)

        suggestions_frame = ttk.Frame(suggestion_frame)
        suggestions_frame.pack(fill=tk.X, pady=(5, 0))

        suggestions = ["爆炸", "动物", "机械", "电子", "环境"]
        for suggestion in suggestions:
            btn = ttk.Button(suggestions_frame, text=suggestion,
                           command=lambda s=suggestion: self.text_query_var.set(s))
            btn.pack(side=tk.LEFT, padx=(0, 5))

    def browse_audio_file(self):
        """浏览选择示例音频文件"""
        file_types = [
            ('音频文件', '*.wav *.mp3 *.flac *.aiff *.m4a *.ogg'),
            ('所有文件', '*.*')
        ]
        file_path = filedialog.askopenfilename(title="选择示例音频文件", filetypes=file_types)
        if file_path:
            self.audio_path_var.set(file_path)

    def perform_search(self):
        """执行搜索"""
        if not self.manager:
            messagebox.showerror("错误", "请先添加音效库")
            return

        current_tab = self.search_notebook.index(self.search_notebook.select())

        if current_tab == 0:  # 音频搜索
            audio_path = self.audio_path_var.get().strip()
            if not audio_path:
                messagebox.showerror("错误", "请选择示例音频文件")
                return
            if not os.path.exists(audio_path):
                messagebox.showerror("错误", "示例音频文件不存在")
                return

            self._perform_audio_search(audio_path)

        else:  # 文本搜索
            query = self.text_query_var.get().strip()
            cur_cat = self.category_var.get()
            if not query:
                # 文本为空：用当前分类名作为查询词，并取消分类过滤
                if cur_cat not in ("all", "所有分类", "", None):
                    self._perform_text_search(cur_cat, no_category=True)
                else:
                    messagebox.showerror("错误", "请输入关键词或选择一个分类")
                return
            # 正常文本搜索：保留当前分类过滤
            self._perform_text_search(query)

    def _perform_audio_search(self, audio_path):
        """执行音频搜索"""
        self.set_status("正在搜索相似音效...")
        self.search_btn.config(state='disabled')

        thread = threading.Thread(target=self._audio_search_thread, args=(audio_path,))
        thread.daemon = True
        thread.start()

    def _audio_search_thread(self, audio_path):
        try:
            top_k = int(self.top_k_var.get())
            category = self.category_var.get()
            if category in ("all", "所有分类", "", None):
                category = None

            scope = self.library_scope_var.get()
            results = []
            if scope == "全部库":
                # 所有库搜索，聚合所有结果后排序截断
                all_results = []
                for m in self.managers:
                    all_results.extend(m.search_by_example(audio_path, top_k=top_k, category=category))
                results = sorted(all_results, key=lambda x: x.get('similarity', 0), reverse=True)[:top_k]
            else:
                # 当前库搜索
                temp_manager = self.manager
                results = temp_manager.search_by_example(audio_path, top_k=top_k, category=category)

            # 检查查询文件是否在结果中，如果不在且相似度足够高，手动添加
            query_in_results = any(result['path'] == audio_path for result in results)
            if not query_in_results and os.path.exists(audio_path):
                try:
                    from app.core.sound_manager import SoundEffectSearch
                    temp_searcher = SoundEffectSearch()
                    features = temp_searcher.extract_audio_features(audio_path)
                    query_result = {
                        'path': audio_path,
                        'category': '查询文件',
                        'tags': ['当前查询'],
                        'duration': temp_manager.get_audio_duration(audio_path) if self.manager else 0,
                        'similarity': 1.0,
                        'distance': 0.0
                    }
                    results.insert(0, query_result)
                except Exception as e:
                    logger.warning(f"无法添加查询文件到结果: {e}")

            self.root.after(0, self._on_search_completed, results, True, "")
        except Exception as e:
            self.root.after(0, self._on_search_completed, [], False, str(e))

    def _perform_text_search(self, query, no_category: bool = False):
        """执行文本搜索"""
        self.set_status("正在搜索音效...")
        self.search_btn.config(state='disabled')

        thread = threading.Thread(target=self._text_search_thread, args=(query, no_category))
        thread.daemon = True
        thread.start()

    def _text_search_thread(self, query, no_category: bool):
        """文本搜索线程函数"""
        try:
            top_k = int(self.top_k_var.get())
            # 根据 no_category 决定是否应用分类过滤
            if no_category:
                category = None
            else:
                category = self.category_var.get()
                if category in ("all", "所有分类", "", None):
                    category = None

            results = []
            scope = self.library_scope_var.get()
            if scope == "全部库":
                # 所有库搜索，每个库都用top_k，最后聚合排序再截断
                all_results = []
                for m in self.managers:
                    all_results.extend(m.search_by_text(query, top_k=top_k, category=category))
                # 聚合排序与截断
                results = sorted(all_results, key=lambda x: x.get('similarity', 0), reverse=True)[:top_k]
            else:
                # 当前库搜索
                if self.manager:
                    results = self.manager.search_by_text(query, top_k=top_k, category=category)
                results = sorted(results, key=lambda x: x.get('similarity', 0), reverse=True)[:top_k]

            self.root.after(0, self._on_search_completed, results, True, "")
        except Exception as e:
            self.root.after(0, self._on_search_completed, [], False, str(e))

    def _on_search_completed(self, results, success, error_msg):
        """搜索完成回调"""
        self.search_btn.config(state='normal')

        if success:
            self.display_results(results)
            self.set_status(f"搜索完成，找到 {len(results)} 个结果")
        else:
            self.set_status(f"搜索失败: {error_msg}")
            messagebox.showerror("错误", f"搜索失败:\n{error_msg}")
