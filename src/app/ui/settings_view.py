"""SettingsMixin：标题栏、背景图自定义、音效标签编辑弹窗。

仅作为方法容器，依赖 SoundSearchApp 提供的共享状态。不要单独实例化。
"""
import os
import json
import logging

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

logger = logging.getLogger(__name__)


class SettingsMixin:
    def create_header(self):
        """创建标题栏"""
        header_frame = ttk.Frame(self.main_container, style='Card.TFrame')
        header_frame.pack(fill=tk.X, pady=(0, 20))

        # 标题和Logo
        title_frame = ttk.Frame(header_frame)
        title_frame.pack(fill=tk.X, padx=20, pady=15)

        logo_label = ttk.Label(title_frame, text="🎵", font=("Segoe UI", 24))
        logo_label.pack(side=tk.LEFT, padx=(0, 10))

        title_label = ttk.Label(title_frame, text="Audio Pool",
                               font=("Segoe UI", 18, "bold"),
                               foreground=self.colors['text_primary'])
        title_label.pack(side=tk.LEFT)

        subtitle_label = ttk.Label(title_frame, text="All For Audio🎮",
                                  font=("Segoe UI", 12),
                                  foreground=self.colors['text_secondary'])
        subtitle_label.pack(side=tk.LEFT, padx=(10, 0))

        # 设置菜单
        settings_menu = tk.Menu(self.root, tearoff=0)
        settings_menu.add_command(label="自定义背景图", command=self.change_background_image)
        settings_menu.add_command(label="自定义音效标签", command=self.edit_sound_keywords)

        settings_btn = ttk.Menubutton(header_frame, text="⚙️ 设置", direction="below", menu=settings_menu)
        settings_btn.pack(side=tk.LEFT, padx=(0, 20))

    def change_background_image(self):
        """自定义更换背景图（支持透明效果）"""
        file_path = filedialog.askopenfilename(title="选择背景图片", filetypes=[("图片文件", "*.png *.jpg *.jpeg *.bmp")])
        if file_path:
            try:
                from PIL import Image, ImageTk
                img = Image.open(file_path).convert("RGBA")  # 强制转换为RGBA
                img = img.resize((self.root.winfo_width(), self.root.winfo_height()), Image.Resampling.LANCZOS)
                alpha = 128  # 可调整为你想要的透明度
                r, g, b, a = img.split()
                a = a.point(lambda p: alpha)
                img = Image.merge("RGBA", (r, g, b, a))
                self.bg_img = ImageTk.PhotoImage(img)
                if hasattr(self, 'bg_label'):
                    self.bg_label.config(image=self.bg_img)
                else:
                    self.bg_label = tk.Label(self.root, image=self.bg_img)
                    self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)
                    self.bg_label.lower()
            except Exception as e:
                messagebox.showerror("错误", f"设置背景图失败: {e}")

    def edit_sound_keywords(self):
        """自定义常见音效标签"""
        config_path = self.SOUND_KEYWORDS_FILE
        try:
            if os.path.exists(config_path):
                with open(config_path, "r", encoding="utf-8") as f:
                    sound_keywords = json.load(f)
            else:
                sound_keywords = {
                    '爆炸': ['爆炸', '冲击', 'boom', 'blast', 'explosion'],
                    '动物': ['动物', '叫声', 'animal', 'dog', 'cat', 'bird'],
                    '车辆': ['车辆', '引擎', 'vehicle', 'car', 'engine'],
                    '自然': ['自然', '环境', 'nature', 'wind', 'rain'],
                    '电子': ['电子', '科技', 'electronic', 'synth', 'beep'],
                    '机械': ['机械', '机器', 'mechanical', 'machine'],
                    '人声': ['人声', '说话', 'human', 'voice', 'speech']
                }
        except Exception:
            sound_keywords = {}

        # 创建弹窗
        win = tk.Toplevel(self.root)
        win.title("自定义音效标签")
        win.geometry("600x400")
        win.transient(self.root)
        win.grab_set()

        tree = ttk.Treeview(win, columns=("tag", "keywords"), show="headings")
        tree.heading("tag", text="标签")
        tree.heading("keywords", text="关键词（逗号分隔）")
        tree.column("tag", width=120)
        tree.column("keywords", width=400)
        tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # 填充数据
        for tag, keywords in sound_keywords.items():
            tree.insert("", "end", values=(tag, ",".join(keywords)))

        # 编辑区
        edit_frame = ttk.Frame(win)
        edit_frame.pack(fill=tk.X, padx=10, pady=5)
        tag_var = tk.StringVar()
        keywords_var = tk.StringVar()
        ttk.Label(edit_frame, text="标签:").pack(side=tk.LEFT)
        tag_entry = ttk.Entry(edit_frame, textvariable=tag_var, width=12)
        tag_entry.pack(side=tk.LEFT, padx=5)
        ttk.Label(edit_frame, text="关键词:").pack(side=tk.LEFT)
        keywords_entry = ttk.Entry(edit_frame, textvariable=keywords_var, width=40)
        keywords_entry.pack(side=tk.LEFT, padx=5)

        def add_or_update():
            tag = tag_var.get().strip()
            keywords = [k.strip() for k in keywords_var.get().split(",") if k.strip()]
            if not tag or not keywords:
                messagebox.showwarning("提示", "标签和关键词不能为空")
                return
            # 更新表格
            for item in tree.get_children():
                vals = tree.item(item, "values")
                if vals[0] == tag:
                    tree.item(item, values=(tag, ",".join(keywords)))
                    break
            else:
                tree.insert("", "end", values=(tag, ",".join(keywords)))
            tag_var.set("")
            keywords_var.set("")

        def delete_selected():
            sel = tree.selection()
            for item in sel:
                tree.delete(item)

        ttk.Button(edit_frame, text="添加/更新", command=add_or_update).pack(side=tk.LEFT, padx=5)
        ttk.Button(edit_frame, text="删除选中", command=delete_selected).pack(side=tk.LEFT, padx=5)

        # 保存按钮
        def save_and_close():
            new_keywords = {}
            for item in tree.get_children():
                tag, keywords = tree.item(item, "values")
                new_keywords[tag] = [k.strip() for k in keywords.split(",") if k.strip()]
            try:
                with open(config_path, "w", encoding="utf-8") as f:
                    json.dump(new_keywords, f, ensure_ascii=False, indent=2)
                messagebox.showinfo("成功", "标签已保存，下次扫描音效库时生效。")
                win.destroy()
            except Exception as e:
                messagebox.showerror("错误", f"标签保存失败: {e}")

        ttk.Button(win, text="保存并关闭", command=save_and_close).pack(pady=10)

        # 支持双击表格行快速编辑
        def on_tree_double_click(event):
            item = tree.selection()
            if item:
                vals = tree.item(item[0], "values")
                tag_var.set(vals[0])
                keywords_var.set(vals[1])
        tree.bind("<Double-1>", on_tree_double_click)
