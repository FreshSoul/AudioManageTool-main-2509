"""LibraryMixin：音效库管理（添加/移除/切换/扫描/统计）。

仅作为方法容器，依赖 SoundSearchApp 提供的共享状态（self.manager(s)、
self.colors、各 widget 等）。不要单独实例化。
"""
import os
import json
import logging
import threading
from pathlib import Path

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from app.core.sound_manager import SoundEffectManager
from app import paths

logger = logging.getLogger(__name__)


class LibraryMixin:
    @staticmethod
    def _norm_path(p: str) -> str:
        """统一标准化路径（用于作为字典key和持久化）"""
        try:
            return os.path.abspath(os.path.normpath(p))
        except Exception:
            return p

    def create_left_panel(self):
        """创建左侧面板"""
        # 库管理部分
        library_section = ttk.LabelFrame(self.left_panel, text="📁 音效库管理",
                                        style='Card.TFrame', padding=15)
        library_section.pack(fill=tk.X, pady=(0, 15))

        self.create_library_widgets(library_section)

        # 搜索部分
        search_section = ttk.LabelFrame(self.left_panel, text="🔍 搜索设置",
                                       style='Card.TFrame', padding=15)
        search_section.pack(fill=tk.BOTH, expand=True)

        self.create_search_widgets(search_section)

    def create_library_widgets(self, parent):
        """创建库管理组件"""
        # 库路径选择
        path_frame = ttk.Frame(parent)
        path_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(path_frame, text="音效库路径:",
                 font=("Segoe UI", 11, "bold"),
                 foreground=self.colors['text_primary']).pack(anchor=tk.W)

        path_input_frame = ttk.Frame(path_frame)
        path_input_frame.pack(fill=tk.X, pady=(5, 0))

        self.library_path_var = tk.StringVar()
        self.path_entry = ttk.Entry(path_input_frame, textvariable=self.library_path_var,
                                   font=("Segoe UI", 10))
        self.path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))

        self.browse_btn = ttk.Button(path_input_frame, text="浏览",
                                    style='Accent.TButton',
                                    command=self.browse_library)
        self.browse_btn.pack(side=tk.RIGHT)
        self.progress = ttk.Progressbar(parent, mode='determinate', style='Modern.Horizontal.TProgressbar', maximum=100)

        # 统计信息
        stats_frame = ttk.Frame(parent)
        stats_frame.pack(fill=tk.X, pady=10)

        self.total_files_var = tk.StringVar(value="总文件: 0")
        self.total_categories_var = tk.StringVar(value="分类: 0")
        self.total_duration_var = tk.StringVar(value="总时长: 0秒")

        ttk.Label(stats_frame, textvariable=self.total_files_var,
                 font=("Segoe UI", 10),
                 foreground=self.colors['text_primary']).pack(side=tk.LEFT, padx=(0, 15))

        ttk.Label(stats_frame, textvariable=self.total_categories_var,
                 font=("Segoe UI", 10),
                 foreground=self.colors['text_primary']).pack(side=tk.LEFT, padx=(0, 15))

        ttk.Label(stats_frame, textvariable=self.total_duration_var,
                 font=("Segoe UI", 10),
                 foreground=self.colors['text_primary']).pack(side=tk.LEFT)

        # 操作按钮
        btn_frame = ttk.Frame(parent)
        btn_frame.pack(fill=tk.X, pady=10)

        self.init_btn = ttk.Button(btn_frame, text="➕ 添加音效库",
                                  style='Accent.TButton',
                                  command=self.initialize_library)
        self.init_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))

        self.rescan_btn = ttk.Button(btn_frame, text="🔄 扫描获取音频特征",
                                    style='Accent.TButton',
                                    command=self.rescan_library)
        self.rescan_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))

        self.clear_btn = ttk.Button(btn_frame, text="🗑️ 清空所有",
                                   style='Accent.TButton',
                                   command=self.clear_all_libraries)
        self.clear_btn.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # 进度条
        self.progress = ttk.Progressbar(parent, mode='indeterminate',
                                       style='Modern.Horizontal.TProgressbar')
        self.progress.pack(fill=tk.X, pady=(10, 0))

        # 已添加库列表
        libraries_frame = ttk.Frame(parent)
        libraries_frame.pack(fill=tk.BOTH, expand=True, pady=(15, 0))

        ttk.Label(libraries_frame, text="已添加音效库:",
                 font=("Segoe UI", 11, "bold"),
                 foreground=self.colors['text_primary']).pack(anchor=tk.W)

        self.library_paths_listbox = tk.Listbox(libraries_frame, height=4,
                                               bg=self.colors['surface'],
                                               fg=self.colors['text_primary'],
                                               borderwidth=1,
                                               relief='solid')
        self.library_paths_listbox.pack(fill=tk.BOTH, expand=True, pady=(5, 0))

        # 右键菜单
        self.library_paths_menu = tk.Menu(self.library_paths_listbox, tearoff=0)
        self.library_paths_menu.add_command(label="设为当前库", command=self.set_current_library)
        self.library_paths_menu.add_command(label="移除库", command=self.remove_library)

        self.library_paths_listbox.bind("<Button-3>", self.show_library_paths_menu)
        self.library_paths_listbox.bind("<Double-1>", self.on_library_double_click)

    def _refresh_library_listbox_styles(self):
        """根据是否已索引为列表项着色：已扫描=绿色背景；未扫描=默认"""
        try:
            for i in range(self.library_paths_listbox.size()):
                p = self.library_paths_listbox.get(i)
                norm = self._norm_path(p)
                m = self.manager_by_path.get(norm) or self.manager_by_path.get(p)
                indexed = False
                if m:
                    try:
                        indexed = m.is_indexed()
                    except Exception:
                        indexed = False
                if indexed:
                    # 已扫描：绿色（Bootstrap success 风格）
                    self.library_paths_listbox.itemconfig(i, background="#d1e0e7", foreground="#0f5132")
                else:
                    # 未扫描：恢复默认
                    self.library_paths_listbox.itemconfig(i, background=self.colors.get('surface', '#ffffff'),
                                                          foreground=self.colors.get('text_primary', '#000000'))
        except Exception:
            # 某些环境不支持逐项着色时静默忽略
            pass

    def show_library_paths_menu(self, event):
        """显示路径列表的右键菜单"""
        try:
            selection = self.library_paths_listbox.curselection()
            if selection:
                self.library_paths_menu.post(event.x_root, event.y_root)
        except Exception as e:
            logger.error(f"显示路径菜单失败: {e}")

    def on_library_double_click(self, event):
        """双击库列表项设为当前库"""
        selection = self.library_paths_listbox.curselection()
        if selection:
            self.set_current_library()

    def set_current_library(self):
        """设置选中的库为当前库"""
        selection = self.library_paths_listbox.curselection()
        if selection:
            library_path = self.library_paths_listbox.get(selection[0])
            norm_path = self._norm_path(library_path)
            if norm_path in self.manager_by_path:
                self.manager = self.manager_by_path[norm_path]
                self.current_library_path = norm_path
                self.library_path_var.set(library_path)
                # 强制刷新元数据
                self.manager.load_metadata()
                scaler = self.manager.load_scaler_cache()
                if scaler:
                    self.manager.searcher.scaler = scaler
                    self.manager.searcher.is_fitted = True
                else:
                    # 如果没有缓存，尝试用特征重新训练
                    feature_vectors = self.manager.load_feature_cache()
                    if feature_vectors:
                        self.manager.searcher.fit_scaler(feature_vectors)
                self.update_statistics()
                self.update_categories()
                self.set_status(f"已切换到音效库: {library_path}")
                self.library_scope_var.set("当前库")
                self.on_library_scope_changed()
                self.display_all_files_in_current_library()
        self._refresh_library_listbox_styles()
        self.update_statistics()
        self.update_categories()

    def display_all_files_in_current_library(self, subfolder: str = ""):
        """异步显示当前库或指定子文件夹内所有文件和文件夹到结果列表，并显示进度条"""
        if not self.manager:
            return

        def load_files():
            results = []
            base_path = Path(self.manager.library_path)
            if subfolder:
                base_path = base_path / subfolder
            try:
                items = list(base_path.iterdir())
            except Exception as e:
                items = []
            total = len(items)
            for idx, item in enumerate(items):
                abs_path = str(item)
                if item.is_dir():
                    results.append({
                        'path': abs_path,
                        'category': '[文件夹]',
                        'tags': [],
                        'duration': '',
                        'similarity': '',
                        'is_folder': True,
                        'filename': item.name
                    })
                else:
                    rel_path = str(item.relative_to(self.manager.library_path))
                    meta = self.manager.metadata.get(rel_path, {})
                    results.append({
                        'path': abs_path,
                        'category': meta.get('category', '未知'),
                        'tags': meta.get('tags', []),
                        'duration': meta.get('duration', 0),
                        'similarity': 1.0,
                        'is_folder': False,
                        'filename': item.name
                    })
                # 优化：仅当百分比变化时更新进度条，避免频繁刷新UI导致卡顿
                percent = int((idx + 1) / total * 100) if total else 100
                if idx % max(1, total // 100) == 0 or idx == total - 1:
                    self.root.after(0, lambda p=percent: self.file_load_progress.config(value=p))
            results.sort(key=lambda x: (not x['is_folder'], x['filename'].lower()))
            self.root.after(0, lambda: self.display_results(results))
            self.root.after(0, lambda: self.file_load_progress.config(value=0))  # 加载完毕清零
            self.current_subfolder = subfolder

        # 加载前进度条清零
        self.file_load_progress.config(value=0)
        threading.Thread(target=load_files, daemon=True).start()

    def remove_library(self):
        """移除选中的音效库"""
        selection = self.library_paths_listbox.curselection()
        if selection:
            library_path = self.library_paths_listbox.get(selection[0])
            norm_path = self._norm_path(library_path)
            if messagebox.askyesno("确认", f"确定要移除音效库吗？\n{library_path}"):
                # 从管理器中移除
                if library_path in self.manager_by_path:
                    del self.manager_by_path[library_path]
                if norm_path in self.manager_by_path:
                    del self.manager_by_path[norm_path]
                # 从列表中移除
                self.managers = [m for m in self.managers if self._norm_path(str(m.library_path)) != norm_path]
                # 更新界面
                self.library_paths_listbox.delete(selection[0])
                # 如果移除的是当前库，切换到其他库
                if self.current_library_path == norm_path:
                    if self.managers:
                        self.manager = self.managers[0]
                        self.current_library_path = str(self.manager.library_path)
                        self.library_path_var.set(self.current_library_path)
                    else:
                        self.manager = None
                        self.current_library_path = ""
                        self.library_path_var.set("")
                self.update_statistics()
                self.update_categories()
                self.save_library_paths()
                self.set_status(f"已移除音效库: {library_path}")
                self._refresh_library_listbox_styles()

    def clear_all_libraries(self):
        """清空所有已添加音效库"""
        if messagebox.askyesno("确认", "确定要清空所有已添加的音效库吗？此操作不可恢复！"):
            # 清空管理器和路径
            self.managers.clear()
            self.manager_by_path.clear()
            self.manager = None
            self.current_library_path = ""
            self.library_paths_listbox.delete(0, tk.END)
            # 删除保存的路径文件
            if os.path.exists(self.LIBRARY_PATHS_FILE):
                os.remove(self.LIBRARY_PATHS_FILE)
            # 可选：删除 chroma_db 索引目录
            chroma_db_path = paths.project_root() / "chroma_db"
            if os.path.exists(chroma_db_path):
                import shutil
                import gc
                try:
                    gc.collect()  # 强制垃圾回收，释放文件句柄
                    shutil.rmtree(chroma_db_path)
                except PermissionError as e:
                    logger.error(f"删除chroma_db失败: {e}")
                    messagebox.showwarning("清理失败", "部分索引文件被占用，建议手动删除chroma_db文件夹。")
            self.update_statistics()
            self.update_categories()
            self.set_status("已清空所有音效库")
            self.total_files_var.set("总文件: 0")
            self.total_categories_var.set("分类: 0")
            self.total_duration_var.set("总时长: 0秒")
            self._refresh_library_listbox_styles()

    def browse_library(self):
        """浏览选择音效库文件夹"""
        folder_path = filedialog.askdirectory(title="选择音效库文件夹")
        if folder_path:
            self.library_path_var.set(folder_path)

    def initialize_library(self):
        """初始化音效库（只添加路径和元数据，不自动扫描）"""
        library_path = self.library_path_var.get().strip()
        if not library_path:
            messagebox.showerror("错误", "请先选择音效库文件夹")
            return

        if not os.path.exists(library_path):
            messagebox.showerror("错误", "选择的文件夹不存在")
            return

        # 检查是否已经添加过
        if library_path in self.manager_by_path:
            messagebox.showinfo("提示", "该音效库已经添加过，无需重复添加。如需开始搜索，请点击“扫描获取音频特征”。")
            return

        self.set_status("正在添加音效库...")
        self.init_btn.config(state='disabled')
        self.rescan_btn.config(state='disabled')
        self.clear_btn.config(state='disabled')
        self.is_indexing = True

        def add_library_thread():
            try:
                manager = SoundEffectManager(library_path)
                self.root.after(0, self._on_library_initialized, manager, len(manager.metadata), True, "")
            except Exception as e:
                self.root.after(0, self._on_library_initialized, None, 0, False, str(e))

        thread = threading.Thread(target=add_library_thread)
        thread.daemon = True
        thread.start()

    def load_all_libraries_on_startup(self):
        """启动时自动加载所有已添加音效库"""
        if os.path.exists(self.LIBRARY_PATHS_FILE):
            try:
                with open(self.LIBRARY_PATHS_FILE, "r", encoding="utf-8") as f:
                    paths = json.load(f)

                self.set_status("正在加载音效库...")
                loaded_paths = set()
                indexed_count = 0
                for path in paths:
                    norm_path = self._norm_path(path)
                    if norm_path in loaded_paths:
                        continue
                    if os.path.exists(norm_path):
                        try:
                            manager = SoundEffectManager(norm_path)
                            self.manager_by_path[norm_path] = manager
                            self.managers.append(manager)
                            if norm_path not in self.library_paths_listbox.get(0, tk.END):
                                self.library_paths_listbox.insert(tk.END, norm_path)
                            loaded_paths.add(norm_path)
                            if manager.is_indexed():
                                indexed_count += 1
                            logger.info(f"成功加载音效库: {norm_path}（已索引={manager.is_indexed()}）")
                        except Exception as e:
                            logger.error(f"加载音效库失败 {norm_path}: {e}")

                if self.managers:
                    self.manager = self.managers[-1]
                    self.current_library_path = str(self.manager.library_path)
                    self.library_path_var.set(self.current_library_path)
                    self.update_statistics()
                    self.update_categories()
                    self.set_status(f"加载完成，共 {len(self.managers)} 个音效库")
                    self._refresh_library_listbox_styles()
                else:
                    self.set_status("未找到可用的音效库")

            except Exception as e:
                logger.error(f"自动加载音效库失败: {e}")
                self.set_status("加载音效库失败")

    def save_library_paths(self):
        """保存所有已添加音效库路径"""
        try:
            paths = [os.path.abspath(os.path.normpath(p)) for p in self.manager_by_path.keys()]
            # 去重
            paths = list(dict.fromkeys(paths))
            with open(self.LIBRARY_PATHS_FILE, "w", encoding="utf-8") as f:
                json.dump(paths, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"保存音效库路径失败: {e}")

    def _on_library_initialized(self, manager, count, success, error_msg):
        """库初始化完成回调（只添加库，不自动扫描）"""
        self.init_btn.config(state='normal')
        self.rescan_btn.config(state='normal')
        self.clear_btn.config(state='normal')
        self.is_indexing = False

        if success and manager:
            self.manager = manager
            # 统一使用标准化后的路径作为key和显示项
            raw_path = self.library_path_var.get()
            norm_path = self._norm_path(raw_path)
            self.current_library_path = norm_path
            if norm_path not in self.manager_by_path:
                self.manager_by_path[norm_path] = manager
                self.managers.append(manager)
                # 列表中使用标准化路径，避免重复
                if norm_path not in self.library_paths_listbox.get(0, tk.END):
                    self.library_paths_listbox.insert(tk.END, norm_path)
            self.save_library_paths()
            self.update_statistics()
            self.update_categories()
            self.set_status(f"音效库已添加，请点击“扫描获取音频特征”获取音效库元数据。")
            messagebox.showinfo("成功", f"音效库已添加！\n如需音频搜索请点击“扫描获取音频特征”。")
            # 新增库后刷新高亮（未扫描为默认色）
            self._refresh_library_listbox_styles()
        else:
            self.set_status(f"添加失败: {error_msg}")
            messagebox.showerror("错误", f"添加失败:\n{error_msg}")

    def rescan_library(self):
        """重新扫描音效库"""
        if not self.manager:
            messagebox.showerror("错误", "请先初始化音效库")
            return

        self.set_status("重新扫描音效库...")
        self.progress.config(mode='determinate', value=0)
        self.progress.pack(fill=tk.X, pady=(10, 0))
        self.init_btn.config(state='disabled')
        self.rescan_btn.config(state='disabled')
        self.clear_btn.config(state='disabled')
        self.is_indexing = True

        thread = threading.Thread(target=self._rescan_library_thread)
        thread.daemon = True
        thread.start()

    def _rescan_library_thread(self):
        """重新扫描音效库的线程函数"""
        def progress_callback(percent):
            self.root.after(0, lambda: self.progress.config(value=percent))
        try:
            count = self.manager.index_sound_library(regenerate=True, progress_callback=progress_callback)
            self.root.after(0, self._on_library_rescanned, count, True, "")
        except Exception as e:
            self.root.after(0, self._on_library_rescanned, 0, False, str(e))

    def _on_library_rescanned(self, count, success, error_msg):
        """库重新扫描完成回调"""
        self.progress.stop()
        self.progress.config(value=0)
        self.init_btn.config(state='normal')
        self.rescan_btn.config(state='normal')
        self.clear_btn.config(state='normal')
        self.is_indexing = False

        if success:
            self.manager.load_metadata()
            self.update_statistics()
            self.update_categories()
            self.set_status(f"扫描完成: 总计 {count} 个音效")
            messagebox.showinfo("成功", f"重新扫描完成！\n总计包含 {count} 个音效。")
            # 自动刷新当前文件夹界面
            self.display_all_files_in_current_library(getattr(self, 'current_subfolder', ""))
            self._refresh_library_listbox_styles()
        else:
            self.set_status(f"扫描失败: {error_msg}")
            messagebox.showerror("错误", f"扫描失败:\n{error_msg}")

    def update_statistics(self):
        """更新统计信息，当前库显示元数据数，全部库显示所有集合总数"""
        scope = self.library_scope_var.get() if hasattr(self, 'library_scope_var') else "当前库"
        if scope == "全部库":
            # 全部库统计
            total_files = sum(m.searcher.collection.count() for m in self.managers)
            total_categories = len(set(cat for m in self.managers for cat in m.get_categories()))
            total_duration = sum(sum(meta.get('duration', 0) for meta in m.metadata.values()) for m in self.managers)
        else:
            # 当前库统计
            manager = None
            if self.current_library_path and self.current_library_path in self.manager_by_path:
                manager = self.manager_by_path[self.current_library_path]
            elif self.manager:
                manager = self.manager
            if manager:
                total_files = len(manager.metadata)
                total_categories = len(manager.get_categories())
                total_duration = sum(meta.get('duration', 0) for meta in manager.metadata.values())
            else:
                total_files = 0
                total_categories = 0
                total_duration = 0

        self.total_files_var.set(f"总文件: {total_files}")
        self.total_categories_var.set(f"分类: {total_categories}")
        self.total_duration_var.set(f"总时长: {total_duration:.0f}秒")

    def update_categories(self):
        """更新分类列表"""
        if self.manager:
            categories = self.manager.get_categories()
            # 增加“所有库”选项
            self.category_combo['values'] = ['所有分类'] + categories
        # 新增：库选择下拉框
        if hasattr(self, 'library_scope_combo'):
            self.library_scope_combo['values'] = ['当前库', '全部库']
