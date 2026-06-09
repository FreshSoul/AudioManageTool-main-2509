"""ResultsMixin：结果列表、文件操作（删除/重命名/改分类）与拖拽。

仅作为方法容器，依赖 SoundSearchApp 提供的共享状态（self.results_tree、
self.managers 等）。不要单独实例化。
"""
import os
import logging
from pathlib import Path

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

from app.ui.dnd import DND_FILES

logger = logging.getLogger(__name__)


class ResultsMixin:
    def create_right_panel(self):
        """创建右侧面板"""
        # 结果标题
        results_header = ttk.Frame(self.right_panel)
        results_header.pack(fill=tk.X, pady=(0, 15))

        self.results_info_var = tk.StringVar(value="找到 0 个结果")
        results_label = ttk.Label(results_header, textvariable=self.results_info_var,
                                font=("Segoe UI", 14, "bold"),
                                foreground=self.colors['text_primary'])
        results_label.pack(side=tk.LEFT)

        # 结果操作按钮
        results_actions = ttk.Frame(results_header)
        results_actions.pack(side=tk.RIGHT)

        results_actions = ttk.Frame(results_header)
        results_actions.pack(side=tk.RIGHT)
        ttk.Button(results_actions, text="⬆️ 返回上级",
                   command=self.go_to_parent_folder).pack(side=tk.LEFT, padx=(5, 0))
        ttk.Button(results_actions, text="📋 复制路径",
                  command=self.copy_selected_path).pack(side=tk.LEFT, padx=(5, 0))
        ttk.Button(results_actions, text="🔄 刷新",
                  command=self.display_all_files_in_current_library).pack(side=tk.LEFT, padx=5)

        # 文件加载进度条
        self.file_load_progress = ttk.Progressbar(self.right_panel, mode='determinate', style='Modern.Horizontal.TProgressbar', maximum=100)
        self.file_load_progress.pack(fill=tk.X, pady=(0, 5))

        # 结果列表
        results_container = ttk.Frame(self.right_panel)
        results_container.pack(fill=tk.BOTH, expand=True)

        self.create_results_widgets(results_container)


        # 新增：预览面板（位于结果和播放器之间）
        self.create_preview_panel(self.right_panel)

    def go_to_parent_folder(self):
        """返回上级文件夹"""
        if hasattr(self, 'current_subfolder') and self.current_subfolder:
            parent = str(Path(self.current_subfolder).parent)
            if parent == ".":
                parent = ""
            self.display_all_files_in_current_library(parent)
            self.set_status(f"已返回上级文件夹: {parent if parent else '库根目录'}")

    def create_results_widgets(self, parent):
        """创建结果展示组件"""
        # 结果列表
        tree_frame = ttk.Frame(parent)
        tree_frame.pack(fill=tk.BOTH, expand=True)
        tree_frame.pack_propagate(False)

        self.results_tree = ttk.Treeview(
            tree_frame,
            columns=('filename', 'category', 'similarity', 'duration', 'path'),
            show='headings',
            height=20
        )

        # 定义列
        columns_config = [
            ('filename', '文件名', 250),
            ('category', '分类', 120),
            ('similarity', '相似度', 100),
            ('duration', '时长', 80),
            ('path', '路径', 400)
        ]

        for col_id, heading, width in columns_config:
            self.results_tree.heading(col_id, text=heading)
            self.results_tree.column(col_id, width=width)

        # 滚动条（始终可见）
        tree_scroll = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.results_tree.yview)
        self.results_tree.configure(yscrollcommand=tree_scroll.set)

        self.results_tree.grid(row=0, column=0, sticky="nsew")
        tree_scroll.grid(row=0, column=1, sticky="ns")

        # 设置权重，保证Treeview和滚动条都能自适应
        tree_frame.rowconfigure(0, weight=1)
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.columnconfigure(1, weight=0)

        parent.pack_propagate(False)

        # 事件绑定

        self.results_tree.bind('<Button-1>', self.on_drag_start)
        self.results_tree.bind('<Double-1>', self.on_result_double_click)
        self.results_tree.bind('<<TreeviewSelect>>', self.on_result_selected)
        self.results_tree.bind('<ButtonRelease-1>', lambda e: self._play_selected_current())
        self.results_tree.bind('<KeyRelease-Up>', lambda e: self._play_selected_current())
        self.results_tree.bind('<KeyRelease-Down>', lambda e: self._play_selected_current())
        # 右键菜单
        self.results_menu = tk.Menu(self.results_tree, tearoff=0)
        self.results_menu.add_command(label="播放/暂停", command=self.toggle_play_pause)
        self.results_menu.add_separator()
        self.results_menu.add_command(label="打开所在文件夹", command=self.open_file_location)
        self.results_menu.add_command(label="复制文件路径", command=self.copy_file_path)
        self.results_menu.add_command(label="重命名文件", command=self.rename_file)
        self.results_tree.bind("<Button-3>", self.on_results_right_click)
        self.results_menu.add_separator()
        self.results_menu.add_command(label="编辑分类", command=self.edit_result_category)
        self.results_tree.bind("<F2>", lambda e: self.rename_file())
        self.results_menu.add_separator()
        self.results_menu.add_command(label="删除文件", command=self.batch_delete_files)
        # 拖拽支持
        if self.dnd_available:
            try:
                self.results_tree.drag_source_register(1, DND_FILES)
                self.results_tree.dnd_bind('<<DragInitCmd>>', self._on_drag_init_results)
                self.results_tree.dnd_bind('<<DragEndCmd>>', lambda e: logger.info("拖拽结束"))
            except Exception as e:
                logger.warning(f"拖拽初始化失败: {e}")
                self.dnd_available = False

    def on_result_selected(self, event):
        self._play_selected_current()

    def batch_delete_files(self):
        """批量删除选中的文件"""
        selection = self.results_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择一个或多个音效")
            return
        confirm = messagebox.askyesno("确认", f"确定要删除选中的 {len(selection)} 个文件吗？此操作不可恢复！")
        if not confirm:
            return
        deleted_count = 0
        for item in selection:
            values = self.results_tree.item(item, 'values')
            file_path = values[4]
            for manager in self.managers:
                if manager.delete_sound(file_path):
                    deleted_count += 1
                    break
        self.set_status(f"已删除 {deleted_count} 个文件")
        self.display_all_files_in_current_library(self.current_subfolder)

    def rename_file(self):
        """重命名选中文件并同步更新 chromadb collection（自动补齐后缀）"""
        selection = self.results_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择一个音效")
            return
        item = selection[0]
        values = self.results_tree.item(item, 'values')
        old_path = values[4]
        old_filename = values[0]
        old_ext = os.path.splitext(old_filename)[1]  # 获取原始扩展名
        new_filename = simpledialog.askstring("重命名文件", f"当前文件名: {old_filename}\n请输入新文件名：")
        if not new_filename or not new_filename.strip():
            return
        new_filename = new_filename.strip()
        # 自动补齐后缀
        if not new_filename.lower().endswith(old_ext.lower()):
            new_filename += old_ext
        new_path = str(Path(old_path).parent / new_filename)
        try:
            renamed = False
            for manager in self.managers:
                if manager.rename_sound(old_path, new_path):
                    renamed = True
                    break
            if not renamed:
                # 文件不属于任何已索引库：仅重命名物理文件
                os.rename(old_path, new_path)
            self.set_status(f"文件已重命名为: {new_filename}")
            self.display_all_files_in_current_library(self.current_subfolder)
        except Exception as e:
            messagebox.showerror("重命名失败", f"重命名失败: {e}")
        current_tab = self.search_notebook.index(self.search_notebook.select())
        if current_tab == 0:  # 音频搜索页
            audio_path = self.audio_path_var.get().strip()
            if audio_path and os.path.exists(audio_path):
                self.perform_search()
            else:
                self.display_all_files_in_current_library()
        else:  # 文本搜索页
            self.perform_search()

    def edit_result_category(self):
        """批量编辑选中音效的分类"""
        selection = self.results_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择一个或多个音效")
            return

        old_category = ""
        if len(selection) == 1:
            values = self.results_tree.item(selection[0], 'values')
            old_category = values[1]
        new_category = simpledialog.askstring(
            "批量编辑分类",
            f"当前分类: {old_category if old_category else '多项'}\n请输入新分类："
        )
        if not new_category or not new_category.strip():
            return

        updated_count = 0
        for item in selection:
            values = self.results_tree.item(item, 'values')
            file_path = values[4]
            for manager in self.managers:
                if manager.update_category(file_path, new_category.strip()):
                    updated_count += 1
                    break

        self.update_categories()
        self.update_statistics()
        self.set_status(f"批量分类已更新为: {new_category.strip()}（共{updated_count}项）")
        self.on_library_scope_changed()
        current_tab = self.search_notebook.index(self.search_notebook.select())
        if current_tab == 0:  # 音频搜索页
            audio_path = self.audio_path_var.get().strip()
            if audio_path and os.path.exists(audio_path):
                self.perform_search()
            else:
                self.display_all_files_in_current_library()
        else:  # 文本搜索页
            self.perform_search()

    def display_results(self, results):
        """显示搜索结果（支持文件夹显示）"""
        # 清空现有结果
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        # 添加新结果
        for result in results:
            filename = os.path.basename(result['path'])
            similarity = f"{result['similarity']*100:.2f}%" if result.get('similarity', '') != '' else ''
            duration = f"{result['duration']:.1f}s" if result.get('duration', '') != '' else ''
            tags = result.get('tags', [])
            is_query_file = '当前查询' in tags
            # 文件夹特殊显示
            if result.get('is_folder', False):
                item_id = self.results_tree.insert('', 'end', values=(
                    filename,
                    result['category'],
                    '',  # 文件夹无相似度
                    '',  # 文件夹无时长
                    result['path']
                ), tags=('folder',))
            else:
                item_id = self.results_tree.insert('', 'end', values=(
                    filename,
                    result['category'],
                    similarity,
                    duration,
                    result['path']
                ))
                if is_query_file:
                    self.results_tree.item(item_id, tags=('query',))
        self.results_info_var.set(f"找到 {len(results)} 个结果")
        # 文件夹高亮
        self.results_tree.tag_configure('folder', background='#e0e7ff', font=('Segoe UI', 10, 'bold'))
        self.results_tree.tag_configure('query', background='#e0f2fe')

    def on_result_double_click(self, event):
        """双击结果项事件：文件夹进入，文件播放"""
        item = self.results_tree.selection()
        if not item:
            return
        item_id = item[0]
        values = self.results_tree.item(item_id, 'values')
        path = values[4]
        category = values[1]
        # 判断是否为文件夹
        if category == '[文件夹]':
            # 进入子文件夹
            rel_subfolder = str(Path(path).relative_to(self.manager.library_path))
            self.display_all_files_in_current_library(rel_subfolder)
            self.set_status(f"已进入文件夹: {rel_subfolder}")
        else:
            self.play_selected_audio()

    def open_file_location(self):
        """打开文件所在文件夹并定位"""
        selection = self.results_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择一个音效")
            return
        item = selection[0]
        values = self.results_tree.item(item, 'values')
        file_path = values[4]
        if os.path.exists(file_path):
            # Windows下定位文件
            os.system(f'explorer /select,"{file_path}"')
        else:
            messagebox.showerror("错误", "文件不存在")

    def on_drag_start(self, event):
        """左键点击仅处理选中；实际拖拽由 tkinterdnd2 在拖动时自动触发"""
        item = self.results_tree.identify_row(event.y)
        if item:
            if item not in self.results_tree.selection():
                self.results_tree.selection_set(item)
        # 若不支持 DND，回退复制路径
        if not self.dnd_available and item:
            values = self.results_tree.item(item, 'values')
            if values and len(values) >= 5:
                file_path = values[4]
                self.root.clipboard_clear()
                self.root.clipboard_append(file_path)
                self.set_status("已复制路径到剪贴板")

    def _on_drag_init_results(self, event):
        try:
            # 先取选中项；若无选中则取鼠标所在行
            sel = self.results_tree.selection()
            if not sel:
                y = event.widget.winfo_pointery() - event.widget.winfo_rooty()
                item = self.results_tree.identify_row(y)
                if item:
                    sel = (item,)
            paths = []
            for item in sel:
                values = self.results_tree.item(item, 'values')
                if not values or len(values) < 5:
                    continue
                p = values[4]
                # 只允许文件，文件夹跳过
                if p and os.path.isfile(p):
                    paths.append(p)

            logger.info(f"拖拽文件: {paths}")

            if not paths:
                # 没有可拖拽文件，返回空数据，DnD 将被取消
                return (('copy',), DND_FILES, '')

            # 用 Tcl 生成正确的列表，兼容空格/特殊字符
            data = self.root.tk.call('list', *paths)

            # 返回三元组：(允许的操作集合, 数据类型, 数据)
            return (('copy',), DND_FILES, data)
        except Exception as e:
            logger.warning(f"拖拽数据提供失败: {e}")
            return (('copy',), DND_FILES, '')

    def copy_selected_path(self):
        """复制选中文件的路径"""
        selection = self.results_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择一个音效")
            return

        item = selection[0]
        values = self.results_tree.item(item, 'values')
        file_path = values[4]

        self.root.clipboard_clear()
        self.root.clipboard_append(file_path)
        self.set_status("已复制文件路径到剪贴板")

    def copy_file_path(self):
        """复制文件路径（右键菜单）"""
        self.copy_selected_path()

    def on_results_right_click(self, event):
        """结果列表右键点击事件（支持多选）"""
        item = self.results_tree.identify_row(event.y)
        current_selection = self.results_tree.selection()
        if item and item not in current_selection:
            # 只有未选中时才设置为当前项
            self.results_tree.selection_set(item)
        # 始终弹出菜单
        self.results_menu.post(event.x_root, event.y_root)
