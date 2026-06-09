"""文本搜索相似度逻辑测试。

只测纯静态/类方法（分词、模糊比率、token 最佳匹配），不构造
SoundEffectManager（那会初始化 ChromaDB）。
"""
from app.core.sound_manager import SoundEffectManager as M


def test_tokenize_dedup_and_lowercase():
    tokens = M._tokenize_query("Boom BOOM 爆炸")
    assert tokens == list(dict.fromkeys(tokens))  # 无重复
    assert all(t == t.lower() for t in tokens)


def test_tokenize_keeps_original_query():
    assert "爆炸 冲击" in M._tokenize_query("爆炸 冲击")


def test_tokenize_empty():
    assert M._tokenize_query("") == []
    assert M._tokenize_query("   ") == []


def test_fuzzy_ratio_bounds():
    assert M._fuzzy_ratio("", "x") == 0.0
    assert M._fuzzy_ratio("explosion", "explosion") == 1.0
    r = M._fuzzy_ratio("explos", "explosion")
    assert 0.0 < r <= 1.0


def test_fuzzy_ratio_substring_is_high():
    assert M._fuzzy_ratio("boom", "big_boom_sound") > 0.5


def test_best_token_sim_picks_max():
    tokens = ["cat", "explosion"]
    # target 与 explosion 高度匹配，应取较高者
    assert M._best_token_sim(tokens, "explosion_01") > 0.5


def test_best_token_sim_empty():
    assert M._best_token_sim([], "x") == 0.0
    assert M._best_token_sim(["x"], "") == 0.0
