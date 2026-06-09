"""ChromaDB 集合名清洗测试。

集合名必须满足 chromadb 约束：3..512 长度、仅 [A-Za-z0-9._-]、
以字母数字开头结尾。中文库名是常见输入，必须被安全转换。
"""
import re

from app.core.sound_manager import _sanitize_collection_name

_VALID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*[A-Za-z0-9]$")


def _assert_valid(name: str):
    assert 3 <= len(name) <= 512, f"长度非法: {len(name)}"
    assert _VALID.match(name), f"含非法字符或首尾非法: {name}"


def test_empty_falls_back_to_default():
    assert _sanitize_collection_name("") == "sound_effects"


def test_chinese_name_becomes_valid():
    _assert_valid(_sanitize_collection_name("绝区零音效库"))


def test_pure_symbols_gets_hashed_fallback():
    # 清洗后过短，应回退到稳定短哈希命名
    name = _sanitize_collection_name("中")
    _assert_valid(name)
    assert name.startswith("col_")


def test_deterministic():
    assert _sanitize_collection_name("星穹铁道") == _sanitize_collection_name("星穹铁道")


def test_long_name_truncated():
    _assert_valid(_sanitize_collection_name("a" * 1000))


def test_already_valid_name_preserved():
    assert _sanitize_collection_name("sound_effects_lib1") == "sound_effects_lib1"
