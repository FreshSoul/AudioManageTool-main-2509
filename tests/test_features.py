"""音频特征提取测试：契约是"恒返回 68 维 float32 向量"。

下游 ChromaDB 维度固定，特征长度漂移会直接破坏向量库，因此这是关键不变量。
会生成临时 WAV 并初始化 SoundEffectSearch（在临时目录建库，测试后自动清理）。
"""
import numpy as np
import pytest
import soundfile as sf

from app.core.sound_manager import SoundEffectSearch

FEATURE_DIM = 68


@pytest.fixture
def searcher(tmp_path):
    return SoundEffectSearch(str(tmp_path / "db"), "test_collection")


@pytest.fixture
def sine_wav(tmp_path):
    sr = 22050
    t = np.linspace(0, 1.0, sr, endpoint=False)
    y = 0.5 * np.sin(2 * np.pi * 440 * t).astype(np.float32)
    path = tmp_path / "sine.wav"
    sf.write(path, y, sr)
    return str(path)


def test_feature_dimension_is_68(searcher, sine_wav):
    vec = searcher.extract_audio_features(sine_wav)
    assert vec.shape == (FEATURE_DIM,)
    assert vec.dtype == np.float32


def test_feature_has_no_nan_or_inf(searcher, sine_wav):
    vec = searcher.extract_audio_features(sine_wav)
    assert np.all(np.isfinite(vec))


def test_missing_file_returns_zero_vector(searcher):
    vec = searcher.extract_audio_features("does_not_exist_12345.wav")
    assert vec.shape == (FEATURE_DIM,)
    assert np.all(vec == 0)


def test_similarity_score_in_unit_range(searcher):
    distances = [0.1, 0.5, 1.2, 2.0]
    for d in distances:
        s = searcher.calculate_enhanced_similarity(d, distances)
        assert 0.0 <= s <= 1.0
