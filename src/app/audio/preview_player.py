import threading
from typing import Optional

import numpy as np
import sounddevice as sd
import soundfile as sf


class PreviewPlayer:
    """流式预览播放器：定位/循环/变速/音量/暂停（自适配声道，向量化插值）"""
    def __init__(self):
        self.data: Optional[np.ndarray] = None      # (frames, channels)
        self.sr: int = 44100
        self.channels: int = 2
        self.frames: int = 0
        self.duration: float = 0.0

        self._stream: Optional[sd.OutputStream] = None
        self._lock = threading.Lock()
        self._finished = threading.Event()

        self.rate: float = 1.0
        self.volume: float = 1.0
        self.loop: bool = False
        self.paused: bool = False
        self.start_sec: float = 0.0
        self.end_sec: float = 0.0
        self.pos_idx: float = 0.0
        self.is_playing: bool = False
        self.current_file: Optional[str] = None

    def load(self, file_path: str) -> bool:
        """载入文件到内存"""
        try:
            data, sr = sf.read(file_path, dtype='float32', always_2d=True)
            self.data = data
            self.sr = int(sr)
            self.channels = int(data.shape[1])
            self.frames = int(data.shape[0])
            self.duration = self.frames / self.sr

            self.start_sec = 0.0
            self.end_sec = self.duration
            self.pos_idx = 0.0
            self.current_file = file_path
            return True
        except Exception:
            self.data = None
            return False

    def play(self):
        """开始播放（向量化插值 + 自适配声道）"""
        if self.data is None or self.frames == 0:
            return False
        self.stop()

        with self._lock:
            s_idx = int(self.start_sec * self.sr)
            e_idx = int(self.end_sec * self.sr)
            if not (s_idx <= int(self.pos_idx) < e_idx):
                self.pos_idx = float(s_idx)
            self._finished.clear()
            self.is_playing = True
            self.paused = False

        def callback(outdata, frames, time_info, status):
            # outdata shape: (frames, device_channels)
            device_ch = outdata.shape[1]
            out = np.zeros((frames, device_ch), dtype=np.float32)

            with self._lock:
                if self.data is None:
                    outdata[:] = out
                    raise sd.CallbackStop()

                start_idx = int(self.start_sec * self.sr)
                end_idx = int(self.end_sec * self.sr)
                pos = float(self.pos_idx)
                rate = float(np.clip(self.rate, 0.25, 4.0))
                vol = float(np.clip(self.volume, 0.0, 1.0))
                loop = bool(self.loop)
                data = self.data
                src_ch = data.shape[1]

                if self.paused:
                    outdata[:] = out
                    return

                # 计算该块所有浮点索引
                idx = pos + rate * np.arange(frames, dtype=np.float64)

                if loop:
                    seg_len = max(1, end_idx - start_idx)
                    idx = start_idx + np.mod(idx - start_idx, seg_len)
                    x0 = np.floor(idx).astype(np.int64)
                    x1 = np.minimum(x0 + 1, end_idx - 1)
                    frac = (idx - x0).astype(np.float32)[:, None]

                    s0 = data[x0]  # (frames, src_ch)
                    s1 = data[x1]
                    buf = ((1.0 - frac) * s0 + frac * s1) * vol  # (frames, src_ch)

                    # 声道自适配
                    if src_ch == device_ch:
                        out[:] = buf
                    elif src_ch > device_ch:
                        # 混缩到更少的声道（常见：2->1）
                        if device_ch == 1:
                            out[:, 0] = np.mean(buf, axis=1)
                        else:
                            out[:, :device_ch] = buf[:, :device_ch]
                    else:
                        # 扩展到更多声道（1->2等）
                        if src_ch == 1:
                            out[:] = np.repeat(buf, device_ch, axis=1)
                        else:
                            out[:, :src_ch] = buf

                    next_pos = idx[-1] + rate
                    self.pos_idx = float(start_idx + ((next_pos - start_idx) % seg_len))
                else:
                    # 非循环：到尾部后静音并结束
                    valid = idx < end_idx - 1
                    n = int(valid.sum())
                    if n > 0:
                        idxv = idx[:n]
                        x0 = np.floor(idxv).astype(np.int64)
                        x1 = np.minimum(x0 + 1, end_idx - 1)
                        frac = (idxv - x0).astype(np.float32)[:, None]
                        s0 = data[x0]
                        s1 = data[x1]
                        buf = ((1.0 - frac) * s0 + frac * s1) * vol
                        if data.shape[1] == device_ch:
                            out[:n] = buf
                        elif data.shape[1] > device_ch:
                            if device_ch == 1:
                                out[:n, 0] = np.mean(buf, axis=1)
                            else:
                                out[:n, :device_ch] = buf[:, :device_ch]
                        else:
                            if data.shape[1] == 1:
                                out[:n] = np.repeat(buf, device_ch, axis=1)
                            else:
                                out[:n, :data.shape[1]] = buf
                    self.pos_idx = float(min(end_idx, pos + rate * frames))
                    if n < frames:
                        self.is_playing = False
                        self._finished.set()
                        outdata[:] = out
                        raise sd.CallbackStop()

            outdata[:] = out

        try:
            self._stream = sd.OutputStream(
                samplerate=self.sr,
                channels=self.channels,   # 请求与源一致，回调仍会自适配设备声道
                dtype='float32',
                callback=callback,
                blocksize=512,
                latency='low'
            )
            self._stream.start()
            return True
        except Exception:
            with self._lock:
                self.is_playing = False
            return False

    def stop(self):
        with self._lock:
            if self._stream is not None:
                try:
                    self._stream.stop()
                    self._stream.close()
                except Exception:
                    pass
                self._stream = None
            self.is_playing = False
            self.paused = False
        self._finished.set()

    def set_position(self, seconds: float):
        if self.data is None:
            return
        with self._lock:
            seconds = max(0.0, min(self.duration, float(seconds)))
            self.pos_idx = seconds * self.sr

    def set_loop(self, start_sec: float, end_sec: float, loop: bool):
        if self.data is None:
            return
        start_sec = max(0.0, min(self.duration, float(start_sec)))
        end_sec = max(start_sec, min(self.duration, float(end_sec)))
        with self._lock:
            self.start_sec = start_sec
            self.end_sec = end_sec
            self.loop = bool(loop)
            s_idx = int(self.start_sec * self.sr)
            e_idx = int(self.end_sec * self.sr)
            if not (s_idx <= int(self.pos_idx) < e_idx):
                self.pos_idx = float(s_idx)

    def set_rate(self, rate: float):
        with self._lock:
            self.rate = float(rate)

    def set_volume(self, volume: float):
        with self._lock:
            self.volume = float(volume)

    def get_time(self) -> float:
        with self._lock:
            return float(self.pos_idx) / float(self.sr) if self.sr > 0 else 0.0

    def pause(self):
        with self._lock:
            if self._stream is not None and self.is_playing:
                self.paused = True

    def resume(self):
        with self._lock:
            if self._stream is not None and self.is_playing:
                self.paused = False

    def toggle_pause(self):
        with self._lock:
            if self._stream is not None and self.is_playing:
                self.paused = not self.paused
                return True
            return False