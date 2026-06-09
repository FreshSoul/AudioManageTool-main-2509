"""PreviewMixin：预览面板、波形绘制与播放控制。

仅作为方法容器，依赖 SoundSearchApp 提供的共享状态（self.preview_player、
self.preview_canvas、各 preview_* 变量等）。不要单独实例化。
"""
import os
import logging

import tkinter as tk
from tkinter import ttk, messagebox

from app.core.sound_manager import stable_hash

logger = logging.getLogger(__name__)


class PreviewMixin:
    def create_preview_panel(self, parent):
        """媒体资源管理器式预览"""
        panel = ttk.LabelFrame(parent, text="🎧", padding=10)
        panel.pack(fill=tk.X, pady=(8, 0))

        # 顶部：时间/按钮
        top = ttk.Frame(panel)
        top.pack(fill=tk.X)

        self.preview_file_var = tk.StringVar(value="未选择文件")
        ttk.Label(top, textvariable=self.preview_file_var).pack(side=tk.LEFT)

        btns = ttk.Frame(top)
        btns.pack(side=tk.RIGHT)
        self.btn_preview_play = ttk.Button(
            btns, text="▶️ 播放",
            command=lambda: (self.play_selected_audio(), self._focus_results()),
            style='Accent.TButton'
        )
        self.btn_preview_play.pack(side=tk.LEFT, padx=4)

        self.btn_preview_stop = ttk.Button(
            btns, text="⏹️ 停止",
            command=lambda: (self.preview_stop(), self._focus_results()),
            style='Accent.TButton'
        )
        self.btn_preview_stop.pack(side=tk.LEFT, padx=4)

        # 禁止按钮用空格/回车被触发
        self._neutralize_space_on_widget(self.btn_preview_play)
        self._neutralize_space_on_widget(self.btn_preview_stop)

        # 波形
        self.preview_canvas = tk.Canvas(panel, height=120, bg="#F3F4F6", highlightthickness=1, highlightbackground="#CBD5E1")
        self.preview_canvas.pack(fill=tk.X, pady=8)
        self.preview_canvas.bind("<Button-1>", self.on_waveform_click)

        # 时间显示
        time_row = ttk.Frame(panel)
        time_row.pack(fill=tk.X)
        self.preview_time_now = tk.StringVar(value="00:00.000")
        self.preview_time_total = tk.StringVar(value="00:00.000")
        ttk.Label(time_row, textvariable=self.preview_time_now, width=12).pack(side=tk.LEFT)
        ttk.Label(time_row, textvariable=self.preview_time_total, width=12).pack(side=tk.RIGHT)

        # 源声道显示
        info_row = ttk.Frame(panel)
        info_row.pack(fill=tk.X, pady=(2, 0))



        # 参数：起止点/循环/变速/音量
        ctrl = ttk.Frame(panel)
        ctrl.pack(fill=tk.X, pady=(6, 0))

        # 使用 Grid 布局以适应不同宽度
        ctrl.columnconfigure(2, weight=1)
        ctrl.columnconfigure(4, weight=1)

        self.preview_loop_var = tk.BooleanVar(value=False)
        self.chk_loop = ttk.Checkbutton(
            ctrl, text="循环",
            variable=self.preview_loop_var,
            command=lambda: (self._apply_preview_bounds(), self._focus_results()))
        self.chk_loop.grid(row=0, column=0, padx=(0, 8), sticky="w")
        self._neutralize_space_on_widget(self.chk_loop)

        ttk.Label(ctrl, text="起点").grid(row=0, column=1, padx=(0, 5), sticky="w")
        self.preview_start_var = tk.DoubleVar(value=0.0)
        self.preview_start_scale = ttk.Scale(
            ctrl, from_=0.0, to=1.0, orient=tk.HORIZONTAL,
            variable=self.preview_start_var,
            command=lambda _=None: (self._apply_preview_bounds(),))
        self.preview_start_scale.grid(row=0, column=2, padx=(0, 10), sticky="ew")

        ttk.Label(ctrl, text="终点").grid(row=0, column=3, padx=(0, 5), sticky="w")
        self.preview_end_var = tk.DoubleVar(value=1.0)
        self.preview_end_scale = ttk.Scale(
            ctrl, from_=0.0, to=1.0, orient=tk.HORIZONTAL,
            variable=self.preview_end_var,
            command=lambda _=None: (self._apply_preview_bounds(),))
        self.preview_end_scale.grid(row=0, column=4, padx=(0, 0), sticky="ew")

        # 速度/音高（右键菜单：恢复默认与预设）
        self.label_rate = ttk.Label(ctrl, text="音高")
        self.label_rate.grid(row=1, column=0, padx=(0, 5), sticky="w", pady=(5,0))

        self.preview_rate_var = tk.DoubleVar(value=1.0)
        self.preview_rate_scale = ttk.Scale(
            ctrl, from_=0.5, to=2.0, orient=tk.HORIZONTAL,
            variable=self.preview_rate_var,
            command=lambda _=None: (self._apply_preview_rate(),),
            length=150
        )
        self.preview_rate_scale.grid(row=1, column=1, columnspan=2, padx=(0, 10), sticky="ew", pady=(5,0))
        # 右键弹出菜单
        self.label_rate.bind("<Button-3>", self._show_rate_menu)
        self.preview_rate_scale.bind("<Button-3>", self._show_rate_menu)


        ttk.Label(ctrl, text="音量").grid(row=1, column=3, padx=(0, 5), sticky="w", pady=(5,0))
        self.preview_vol_var = tk.DoubleVar(value=0.9)
        self.preview_vol_scale = ttk.Scale(
            ctrl, from_=0.0, to=1.0, orient=tk.HORIZONTAL,
            variable=self.preview_vol_var,
            command=lambda _=None: (self._apply_preview_volume(),)
        )
        self.preview_vol_scale.grid(row=1, column=4, padx=(0, 0), sticky="ew", pady=(5,0))

    def _show_rate_menu(self, event):
        """右键‘速度/音高’弹出菜单：恢复默认/常用预设"""
        try:
            menu = tk.Menu(self.root, tearoff=0)
            menu.add_command(label="恢复默认 (1.0x)", command=lambda: self._set_rate(1.0))
            menu.add_separator()
            presets = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0]
            for r in presets:
                menu.add_command(label=f"{r}x", command=lambda rr=r: self._set_rate(rr))
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                menu.grab_release()
            except Exception:
                pass

    def _set_rate(self, rate: float):
        """设置速度/音高并立即生效"""
        self.preview_rate_var.set(rate)
        self._apply_preview_rate()
        self._focus_results()

    def on_waveform_click(self, event):
        """点击波形定位播放位置"""
        if not getattr(self, "_current_preview_path", None):
            return
        w = max(1, int(self.preview_canvas.winfo_width()))
        t = getattr(self, "_current_preview_duration", 0.0)
        if t <= 0:
            return
        sec = (event.x / w) * t
        self.preview_player.set_position(sec)
        self._draw_playhead(sec)
        self.preview_time_now.set(self._fmt_time(sec))

    def prepare_preview(self, file_path: str):
        """载入文件并绘制波形"""
        self._current_preview_path = file_path
        ok = self.preview_player.load(file_path)
        if not ok:
            self.preview_file_var.set("无法载入预览")
            return
        self.preview_file_var.set(f"预览: {file_path}")
        duration = self.preview_player.duration
        self._current_preview_duration = duration
        self.preview_time_now.set("00:00.000")
        self.preview_time_total.set(self._fmt_time(duration))

        if hasattr(self, 'player_ch_var'):
            ch = getattr(self.preview_player, 'channels', None)


       # 不重置用户的循环/起止设置，改为按比例套用到新文件
        start_ratio = float(self.preview_start_var.get()) if hasattr(self, 'preview_start_var') else 0.0
        end_ratio = float(self.preview_end_var.get()) if hasattr(self, 'preview_end_var') else 1.0
        start_ratio = max(0.0, min(1.0, start_ratio))
        end_ratio = max(start_ratio, min(1.0, end_ratio))
        self.preview_start_var.set(start_ratio)
        self.preview_end_var.set(end_ratio)
        # 立即应用循环到新文件
        self._apply_preview_bounds()
        self._apply_preview_rate()
        self._apply_preview_volume()

        # 绘制波形（缓存）
        self._draw_waveform_cached(file_path, duration)
        self._draw_playhead(0.0)

    def _draw_waveform_cached(self, file_path: str, duration: float):
        """快速波形：分块峰值 + 磁盘缓存（支持多声道）。
        立体声：上半区=左声道，下半区=右声道；多于2声道仅取前2个。
        """
        width = max(600, int(self.preview_canvas.winfo_width()) or 600)
        cache_key = f"{file_path}|{width}"
        if cache_key in self._waveform_cache:
            ch, L, R = self._waveform_cache[cache_key]
            self._draw_waveform_channels(ch, L, R)
            return

        # 组合文件mtime用于失效
        try:
            mtime = int(os.path.getmtime(file_path))
        except Exception:
            mtime = 0
        safe_key = stable_hash(f"{file_path}|{mtime}|{width}")
        disk_cache_npz = self._wave_cache_dir / f"{safe_key}.npz"
        disk_cache_npy = self._wave_cache_dir / f"{safe_key}.npy"  # 兼容旧缓存（单声道）

        # 优先读 .npz（多声道）
        try:
            import numpy as np
            if disk_cache_npz.exists():
                z = np.load(disk_cache_npz)
                ch = int(z["ch"])
                L = z["L"].astype(np.float32).tolist()
                R = z["R"].astype(np.float32).tolist() if "R" in z.files else None
                self._waveform_cache[cache_key] = (ch, L, R)
                self._draw_waveform_channels(ch, L, R)
                return
            # 兼容旧的单通道缓存
            if disk_cache_npy.exists():
                L = np.load(disk_cache_npy).astype(np.float32).tolist()
                self._waveform_cache[cache_key] = (1, L, None)
                self._draw_waveform_channels(1, L, None)
                return
        except Exception:
            pass

        # 生成：分块读取并对各声道取峰值
        try:
            import numpy as np
            import soundfile as sf
            with sf.SoundFile(file_path, mode='r') as f:
                total = len(f)
                ch = int(f.channels)
                if total <= 0:
                    raise RuntimeError("empty audio")
                hop = max(1, total // width)
                L, R = [], []
                for block in f.blocks(blocksize=hop, dtype='float32', always_2d=True):
                    if len(L) >= width:
                        break
                    if ch == 1:
                        amp = float(np.max(np.abs(block[:, 0]))) if block.size else 0.0
                        L.append(amp)
                    else:
                        l = float(np.max(np.abs(block[:, 0]))) if block.size else 0.0
                        r = float(np.max(np.abs(block[:, 1]))) if (block.size and block.shape[1] > 1) else l
                        L.append(l); R.append(r)
                if not L:
                    L = [0.0]
                # 归一化到 [0,1]
                if ch == 1:
                    mx = max(L) if L else 1.0
                    mx = mx if mx > 1e-9 else 1.0
                    L = (np.asarray(L, dtype=np.float32) / mx).tolist()
                    R_out = None
                else:
                    mx = max(max(L), max(R)) if (L and R) else 1.0
                    mx = mx if mx > 1e-9 else 1.0
                    L = (np.asarray(L, dtype=np.float32) / mx).tolist()
                    R = (np.asarray(R, dtype=np.float32) / mx).tolist()
                    R_out = R

            # 写 .npz 缓存
            try:
                import numpy as np
                if R_out is None:
                    np.savez(disk_cache_npz, ch=np.array(1, dtype=np.int32), L=np.asarray(L, dtype=np.float32))
                else:
                    np.savez(disk_cache_npz, ch=np.array(2, dtype=np.int32),
                             L=np.asarray(L, dtype=np.float32),
                             R=np.asarray(R_out, dtype=np.float32))
            except Exception:
                pass

            self._waveform_cache[cache_key] = (1 if R_out is None else 2, L, R_out)
            self._draw_waveform_channels(1 if R_out is None else 2, L, R_out)
        except Exception:
            self.preview_canvas.delete("all")
            w = max(1, int(self.preview_canvas.winfo_width()))
            h = int(self.preview_canvas.winfo_height())
            self.preview_canvas.create_line(0, h//2, w, h//2, fill="#94A3B8")

    def _draw_waveform_channels(self, ch: int, L, R=None):
        """绘制多声道波形：2ch 时分别画两条独立中线（上=左声道线，中间留白，下=右声道线）"""
        self.preview_canvas.delete("all")
        w = max(1, int(self.preview_canvas.winfo_width()))
        h = int(self.preview_canvas.winfo_height())
        if not L:
            self.preview_canvas.create_line(0, h//2, w, h//2, fill="#94A3B8")
            return

        n = len(L)
        scale_x = w / max(1, n)
        margin = 6

        if ch == 1 or not R:
            # 单声道：居中一条中线
            baseline = h // 2
            amp_h = (h - 2 * margin) * 0.46
            for i, v in enumerate(L):
                x = int(i * scale_x)
                y = float(v) * amp_h
                self.preview_canvas.create_line(x, baseline - y, x, baseline + y, fill="#738088")
            self.preview_canvas.create_line(0, baseline, w, baseline, fill="#CBD5E1")
        else:
            # 立体声：两条完整中线
            region_h = (h - 2 * margin) / 2.0
            base_L = int(margin + region_h * 0.5)          # 上方中线（左声道）
            base_R = int(margin + region_h + region_h * 0.5)  # 下方中线（右声道）
            amp_h = region_h * 0.9 * 0.5  # 上下振幅
            color_L = "#738088"  # 左
            color_R = "#738088"  # 右
            for i, (vl, vr) in enumerate(zip(L, R)):
                x = int(i * scale_x)
                yl = float(vl) * amp_h
                yr = float(vr) * amp_h
                self.preview_canvas.create_line(x, base_L - yl, x, base_L + yl, fill=color_L)
                self.preview_canvas.create_line(x, base_R - yr, x, base_R + yr, fill=color_R)
            # 两条中线
            self.preview_canvas.create_line(0, base_L, w, base_L, fill="#CBD5E1")
            self.preview_canvas.create_line(0, base_R, w, base_R, fill="#CBD5E1")

        # 边框
        self.preview_canvas.create_rectangle(1, 1, w-1, h-1, outline="#000000")

    def _draw_playhead(self, sec: float):
        # 清除旧指针
        self.preview_canvas.delete("playhead")
        dur = getattr(self, "_current_preview_duration", 0.0)
        if dur <= 0:
            return
        w = max(1, int(self.preview_canvas.winfo_width()))
        h = int(self.preview_canvas.winfo_height())
        x = int((sec / dur) * w)
        self.preview_canvas.create_line(x, 0, x, h, fill="#000000", width=2, tags="playhead")

    def preview_play(self):
        if not hasattr(self, "_current_preview_path"):
            return
        # 应用当前参数
        self._apply_preview_bounds()
        self._apply_preview_rate()
        self._apply_preview_volume()
        if self.preview_player.play():
            if hasattr(self, 'player_status_var') and getattr(self, "_current_preview_path", None):
                self.player_status_var.set(f"正在播放: {os.path.basename(self._current_preview_path)}")
            self._start_preview_timer()

    def preview_stop(self):
        self.preview_player.stop()
        self._stop_preview_timer()
        if hasattr(self, 'player_status_var'):
            self.player_status_var.set("已停止")

    def _apply_preview_bounds(self):
        dur = getattr(self, "_current_preview_duration", 0.0)
        if dur <= 0:
            return
        start_ratio = float(self.preview_start_var.get())
        end_ratio = float(self.preview_end_var.get())
        if end_ratio < start_ratio:
            end_ratio = start_ratio
            self.preview_end_var.set(end_ratio)
        s = start_ratio * dur
        e = max(s, end_ratio * dur)
        self.preview_player.set_loop(s, e, self.preview_loop_var.get())

    def _apply_preview_rate(self):
        self.preview_player.set_rate(self.preview_rate_var.get())

    def _apply_preview_volume(self):
        self.preview_player.set_volume(self.preview_vol_var.get())

    def _start_preview_timer(self):
        self._stop_preview_timer()
        def tick():
            if self.preview_player and self.preview_player.is_playing:
                t = self.preview_player.get_time()
                self.preview_time_now.set(self._fmt_time(t))
                self._draw_playhead(t)
                self._preview_timer_id = self.root.after(33, tick)
            else:
                # 播放结束
                if hasattr(self, 'player_status_var'):
                    self.player_status_var.set("已停止")
                self._preview_timer_id = None
        self._preview_timer_id = self.root.after(33, tick)

    def _stop_preview_timer(self):
        if self._preview_timer_id:
            try:
                self.root.after_cancel(self._preview_timer_id)
            except Exception:
                pass
            self._preview_timer_id = None

    @staticmethod
    def _fmt_time(sec: float) -> str:
        s = max(0.0, float(sec))
        ms = int(round((s - int(s)) * 1000))
        m = int(s) // 60
        s_i = int(s) % 60
        return f"{m:02d}:{s_i:02d}.{ms:03d}"

    def _play_selected_current(self):
        """将当前选中项载入并播放（跳过文件夹）"""
        sel = self.results_tree.selection()
        if not sel:
            return
        vals = self.results_tree.item(sel[0], 'values')
        if not vals or len(vals) < 5:
            return
        if vals[1] == '[文件夹]':
            return
        file_path = vals[4]
        if not hasattr(self, "_current_preview_path") or self._current_preview_path != file_path:
            self.prepare_preview(file_path)
        self.preview_play()
        if hasattr(self, 'player_status_var'):
            self.player_status_var.set(f"正在播放: {os.path.basename(file_path)}")
        self.set_status("音频播放中...")

    def play_selected_audio(self):
        """播放选中的音频"""
        selection = self.results_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择一个音效")
            return

        item = selection[0]
        values = self.results_tree.item(item, 'values')
        file_path = values[4]  # path列

        # 若未加载或更换文件，先准备预览
        if not hasattr(self, "_current_preview_path") or self._current_preview_path != file_path:
            self.prepare_preview(file_path)

        self.preview_play()
        if hasattr(self, 'player_status_var'):
            self.player_status_var.set(f"正在播放: {os.path.basename(file_path)}")
        self.set_status("音频播放中...")

    def toggle_play_pause(self):
        """播放/暂停（PreviewPlayer）"""
        # 若还没选择文件，尝试播放当前选中项
        if not getattr(self.preview_player, "current_file", None):
            self.play_selected_audio()
            return

        changed = self.preview_player.toggle_pause()
        if not changed:
            # 若已停止，则直接播放
            self.preview_play()
            base = os.path.basename(self.preview_player.current_file) if self.preview_player.current_file else ""
            if hasattr(self, 'player_status_var'):
                self.player_status_var.set(f"正在播放: {base}")
            self.set_status("音频继续播放")
            return

        if self.preview_player.paused:
            if hasattr(self, 'player_status_var'):
                self.player_status_var.set("已暂停")
            self.set_status("音频暂停")
        else:
            base = os.path.basename(self.preview_player.current_file) if self.preview_player.current_file else ""
            if hasattr(self, 'player_status_var'):
                self.player_status_var.set(f"正在播放: {base}")
            self.set_status("音频继续播放")
