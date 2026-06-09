"""稳定哈希 / 向量 ID 的确定性测试。

这是本项目此前最严重 bug 的回归测试：内置 hash() 受 PYTHONHASHSEED 影响，
进程重启后对同一路径返回不同值，导致删除/重命名时定位不到旧向量。
stable_hash / stable_sound_id 必须在任何进程、任何 seed 下都返回相同结果。
"""
import os
import subprocess
import sys
from pathlib import Path

from app.core.sound_manager import stable_hash, stable_sound_id


def test_stable_hash_is_deterministic():
    assert stable_hash("hello") == stable_hash("hello")


def test_stable_hash_differs_for_different_input():
    assert stable_hash("a") != stable_hash("b")


def test_stable_hash_is_hex_md5_length():
    assert len(stable_hash("anything")) == 32
    int(stable_hash("anything"), 16)  # 必须是合法十六进制


def test_stable_sound_id_prefix():
    assert stable_sound_id("C:/x/y.wav").startswith("sound_")


def test_stable_sound_id_path_normalized():
    # 同一文件的不同写法应解析为同一 ID
    a = stable_sound_id("C:/foo/../foo/bar.wav")
    b = stable_sound_id("C:/foo/bar.wav")
    assert a == b


def test_stable_hash_survives_hashseed_change():
    """在不同 PYTHONHASHSEED 的子进程里计算同一字符串，结果必须一致。

    这正是内置 hash() 做不到、而本项目曾因此损坏数据的地方。
    """
    src_dir = str(Path(__file__).resolve().parent.parent / "src")
    code = (
        "import sys; sys.path.insert(0, r'%s'); "
        "from app.core.sound_manager import stable_hash; "
        "print(stable_hash('determinism-check'))" % src_dir
    )
    outputs = []
    for seed in ("0", "1", "12345"):
        env = dict(os.environ, PYTHONHASHSEED=seed)
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True, text=True, env=env, check=True,
        )
        outputs.append(result.stdout.strip())
    assert len(set(outputs)) == 1, f"哈希随 seed 变化: {outputs}"
