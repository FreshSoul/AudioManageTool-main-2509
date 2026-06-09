import os
import json
import hashlib
import librosa
import numpy as np
import chromadb
from pathlib import Path
from sklearn.preprocessing import StandardScaler
from typing import List, Dict, Any
import concurrent.futures
import pickle
import logging
import re
import soundfile as sf
from app import paths
try:
    from rapidfuzz import fuzz
except Exception:
    fuzz = None
try:
    import jieba
except Exception:
    jieba = None 
# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def stable_hash(text: str) -> str:
    """跨进程稳定的哈希（十六进制）。

    内置 hash() 默认随机化（PYTHONHASHSEED），同一字符串在不同进程会得到
    不同结果。任何被持久化或需要跨会话复现的标识（向量 ID、集合名、磁盘缓存
    键）都必须用此函数，否则重启后无法定位旧数据，导致删除/重命名失效与脏数据
    堆积。
    """
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def stable_sound_id(audio_path: str) -> str:
    """音效在向量库中的稳定唯一 ID（基于绝对路径）。"""
    try:
        key = str(Path(audio_path).resolve())
    except Exception:
        key = str(audio_path)
    return f"sound_{stable_hash(key)}"


def _sanitize_collection_name(name: str) -> str:
    """将任意字符串转换为 chromadb 合法的 collection 名称"""
    if not name:
        return "sound_effects"
    # 替换非法字符为下划线
    s = re.sub(r'[^A-Za-z0-9._-]', '_', name)
    # 去除开头/结尾非法字符（确保以字母或数字开头/结尾）
    s = re.sub(r'^[^A-Za-z0-9]+', '', s)
    s = re.sub(r'[^A-Za-z0-9]+$', '', s)
    # 保证长度在 3..512
    if len(s) < 3:
        s = f"col_{stable_hash(name)[:8]}"
    if len(s) > 512:
        s = s[:512]
    return s

class SoundEffectSearch:
    def __init__(self, persist_directory: str = "./chroma_db", collection_name: str = "sound_effects"):
        self.persist_directory = persist_directory
        self.client = chromadb.PersistentClient(path=persist_directory)
        # 使用合法化后的 collection 名称
        safe_name = _sanitize_collection_name(collection_name)
        # 若清洗后退化为通用名，追加短哈希避免冲突（中文库名常见）
        if safe_name == "sound_effects":
            try:
                uniq = stable_hash(str(Path(persist_directory).resolve()))[:8]
                safe_name = f"{safe_name}_{uniq}"
            except Exception:
                pass
        
        # 先 get，不行再 create；create 若提示已存在，再次 get 兜底
        try:
            self.collection = self.client.get_collection(name=safe_name)
            try:
                cnt = self.collection.count()
                logger.info(f"加载现有音效集合（{safe_name}），包含 {cnt} 个音效")
            except Exception:
                logger.info(f"加载现有音效集合（{safe_name}）")
        except Exception:
            try:
                logger.info(f"创建新的音效集合: {safe_name}")
                self.collection = self.client.create_collection(
                    name=safe_name,
                    metadata={"description": f"Sound effects search database for {safe_name}"},
                )
            except Exception:
                # 已存在/并发等情况下回退到 get
                self.collection = self.client.get_collection(name=safe_name)
                logger.info(f"集合已存在，已获取：{safe_name}")
        
        self.scaler = StandardScaler()
        self.is_fitted = False
        self.feature_vectors = []
        
    def extract_audio_features(self, audio_path: str) -> np.ndarray:
        """
        提取音频特征向量
        返回: 68维特征向量
        """
        try:
            y, sr = librosa.load(audio_path, sr=22050, duration=5)

            features = []

            # 1) MFCC: 13均值 + 13标准差 = 26
            mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
            features.extend(mfcc.mean(axis=1).tolist())
            features.extend(mfcc.std(axis=1).tolist())

            # 2) 频谱质心: 2
            sc = librosa.feature.spectral_centroid(y=y, sr=sr)
            features.append(float(sc.mean()))
            features.append(float(sc.std()))

            # 3) 频谱带宽: 2
            sb = librosa.feature.spectral_bandwidth(y=y, sr=sr)
            features.append(float(sb.mean()))
            features.append(float(sb.std()))

            # 4) 滚降点: 2
            ro = librosa.feature.spectral_rolloff(y=y, sr=sr)
            features.append(float(ro.mean()))
            features.append(float(ro.std()))

            # 5) 零交叉率: 2
            zcr = librosa.feature.zero_crossing_rate(y)
            features.append(float(zcr.mean()))
            features.append(float(zcr.std()))

            # 6) RMS: 2
            rms = librosa.feature.rms(y=y)
            features.append(float(rms.mean()))
            features.append(float(rms.std()))

            # 7) 色度: 12均值 + 12标准差 = 24
            chroma = librosa.feature.chroma_stft(y=y, sr=sr)
            features.extend(chroma.mean(axis=1).tolist())
            features.extend(chroma.std(axis=1).tolist())

            # 8) 节奏: 1
            tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
            features.append(float(tempo))

            # 9) 频谱对比度: 只取均值=7（固定 n_bands=6 -> 7行）
            contrast = librosa.feature.spectral_contrast(y=y, sr=sr, n_bands=6)
            features.extend(contrast.mean(axis=1).tolist())

            if len(features) != 68:
                logger.error(f"特征长度异常: {len(features)}，应为68。文件: {audio_path}")
                # 返回零向量而不是抛出异常
                return np.zeros(68, dtype=np.float32)

            vec = np.array(features, dtype=np.float32)
            vec = np.nan_to_num(vec, nan=0.0, posinf=0.0, neginf=0.0)
            return vec

        except Exception as e:
            logger.error(f"提取特征失败 {audio_path}: {e}")
            # 返回零向量而不是抛出异常，避免影响整个搜索过程
            return np.zeros(68, dtype=np.float32)
    
    def fit_scaler(self, feature_vectors: List[np.ndarray]):
        """训练特征标准化器"""
        if feature_vectors:
            try:
                self.scaler.fit(feature_vectors)
                self.is_fitted = True
                logger.info("特征标准化器训练完成")
            except Exception as e:
                logger.error(f"标准化器训练失败: {e}")
                self.is_fitted = False
    def exists_in_collection(self, audio_path: str) -> bool:
        """判断音效是否已在数据库中"""
        try:
            # 查询是否有相同 document（即文件路径）
            results = self.collection.get(where={"document": audio_path})
            return bool(results and results.get('documents') and audio_path in results['documents'])
        except Exception as e:
            logger.warning(f"查重失败: {e}")
            return False
    
    def add_sound_effect(self, audio_path: str, metadata: Dict[str, Any], features: np.ndarray = None):
        """添加音效到搜索库"""
        # 查重：已存在则跳过
        if self.exists_in_collection(audio_path):
            logger.info(f"音效已存在，跳过: {audio_path}")
            return False
        try:
            if features is None:
                features = self.extract_audio_features(audio_path)
            
            # 检查特征是否有效（非全零）
            if np.all(features == 0):
                logger.warning(f"跳过无效特征文件: {audio_path}")
                return False
                
            self.feature_vectors.append(features)
            
            # 标准化特征
            if self.is_fitted:
                try:
                    features_normalized = self.scaler.transform([features])[0]
                except Exception as e:
                    logger.warning(f"特征标准化失败，使用原始特征: {e}")
                    features_normalized = features
            else:
                features_normalized = features
            
            # 生成唯一ID（跨进程稳定）
            file_id = stable_sound_id(audio_path)

            # 修正tags为字符串
            metadata = metadata.copy()
            if isinstance(metadata.get('tags'), list):
                metadata['tags'] = ','.join(metadata['tags'])

            # 存储到向量数据库
            self.collection.add(
                embeddings=[features_normalized.tolist()],
                documents=[audio_path],
                metadatas=[metadata],
                ids=[file_id]
            )
            
            logger.info(f"成功添加音效: {audio_path}")
            return True
            
        except Exception as e:
            logger.error(f"添加音效失败 {audio_path}: {e}")
            return False
    
    def search_similar(self, query_audio_path: str, top_k: int = 10, category_filter: str = None, 
                      similarity_threshold: float = 0.3):
        """优化版相似音效搜索算法"""
        try:
            # 1. 提取查询音频特征
            query_features = self.extract_audio_features(query_audio_path)
            
            if np.all(query_features == 0):
                logger.warning(f"查询音频特征提取失败: {query_audio_path}")
                return []
            
            # 2. 特征标准化
            if self.is_fitted:
                try:
                    query_features_normalized = self.scaler.transform([query_features])[0]
                except Exception as e:
                    logger.warning(f"查询特征标准化失败，使用原始特征: {e}")
                    query_features_normalized = query_features
            else:
                query_features_normalized = query_features
            
            # 3. 执行搜索
            initial_top_k = min(top_k * 3, 100)  # 限制最大搜索数量
            results = self.collection.query(
                query_embeddings=[query_features_normalized.tolist()],
                n_results=initial_top_k
            )
            
            if not results['documents'] or not results['documents'][0]:
                return []
            
            # 4. 处理搜索结果
            distances = results['distances'][0]
            metadatas = results['metadatas'][0]
            documents = results['documents'][0]
            
            # 5. 计算优化的相似度分数
            scored_results = []
            for i, (metadata, distance, document) in enumerate(zip(metadatas, distances, documents)):
                # 应用分类过滤
                if category_filter and metadata.get('category') != category_filter:
                    continue
                
                # 计算优化的相似度
                similarity = self.calculate_enhanced_similarity(distance, distances)
                
                # 应用时长权重
                duration = metadata.get('duration', 0)
                if duration > 0 and duration < 2.0:  # 短于2秒的音效给予轻微加分
                    similarity = min(1.0, similarity * (1.0 + (2.0 - duration) * 0.05))
                
                if similarity >= similarity_threshold:
                    # 修复tags字段处理
                    tags_str = metadata.get('tags', '')
                    if isinstance(tags_str, str) and tags_str:
                        tags_list = [tag.strip() for tag in tags_str.split(',')]
                    else:
                        tags_list = []
                    
                    scored_results.append({
                        'path': document,
                        'category': metadata.get('category', '未知'),
                        'tags': tags_list,
                        'duration': duration,
                        'similarity': float(similarity),
                        'distance': float(distance)
                    })
            
            # 6. 结果排序和筛选
            scored_results.sort(key=lambda x: x['similarity'], reverse=True)
            
            # 应用多样性过滤，避免返回过于相似的结果
            if len(scored_results) > top_k:
                final_results = self.diversity_filter(scored_results, top_k)
            else:
                final_results = scored_results
            
            logger.info(f"搜索完成: 查询={os.path.basename(query_audio_path)}, 初始结果={len(scored_results)}, 最终结果={len(final_results)}")
            return final_results
            
        except Exception as e:
            logger.error(f"搜索失败 {query_audio_path}: {e}")
            return []

    def calculate_enhanced_similarity(self, distance: float, all_distances: list) -> float:
        """计算优化的相似度分数"""
        if not all_distances:
            return 0.0
        
        # 方法1: 基于距离分布的归一化
        min_dist = min(all_distances)
        max_dist = max(all_distances)
        
        if max_dist - min_dist < 1e-6:  # 所有距离相同
            norm_distance = 0.0
        else:
            norm_distance = (distance - min_dist) / (max_dist - min_dist)
        
        similarity1 = 1.0 - norm_distance
        
        # 方法2: 指数衰减
        mean_dist = np.mean(all_distances)
        if mean_dist > 0:
            # 使用指数衰减函数，距离越小相似度越高
            similarity2 = np.exp(-distance / (mean_dist * 0.5))
        else:
            similarity2 = 1.0 if distance == 0 else 0.0
        
        # 方法3: 排名权重
        sorted_distances = sorted(all_distances)
        rank = sorted_distances.index(distance) / len(sorted_distances)
        similarity3 = 1.0 - rank
        
        # 加权组合三种方法
        final_similarity = (
            0.5 * similarity1 +    # 主要依赖归一化距离
            0.3 * similarity2 +    # 指数衰减给予小距离更高权重
            0.2 * similarity3      # 排名信息
        )
        
        return max(0.0, min(1.0, final_similarity))

    def diversity_filter(self, results: list, top_k: int, diversity_threshold: float = 0.8) -> list:
        """多样性过滤，避免返回过于相似的结果"""
        if len(results) <= top_k:
            return results
        
        selected_results = []
        remaining_results = results.copy()
        
        while len(selected_results) < top_k and remaining_results:
            # 选择当前最佳结果
            best_result = remaining_results.pop(0)
            selected_results.append(best_result)
            
            if not remaining_results:
                break
            
            # 过滤掉与已选结果过于相似的结果
            remaining_results = [
                result for result in remaining_results 
                if not self.is_too_similar(best_result, result, diversity_threshold)
            ]
        
        # 如果多样性过滤导致结果太少，补充一些高相似度的
        if len(selected_results) < top_k:
            additional_needed = top_k - len(selected_results)
            # 从原始结果中取一些未被选中的高相似度结果
            for result in results:
                if result not in selected_results and len(selected_results) < top_k:
                    selected_results.append(result)
        
        # 按相似度重新排序
        selected_results.sort(key=lambda x: x['similarity'], reverse=True)
        return selected_results

    def is_too_similar(self, result1: dict, result2: dict, threshold: float = 0.8) -> bool:
        """判断两个结果是否过于相似"""
        # 基于路径的精确匹配
        if result1['path'] == result2['path']:
            return True
        
        # 基于分类的相似性
        if (result1['category'] == result2['category'] and 
            result1['category'] not in ['未知', '未分类']):
            # 同分类且相似度都很高，可能过于相似
            if result1['similarity'] > 0.7 and result2['similarity'] > 0.7:
                return True
        
        # 基于时长的相似性
        duration_diff = abs(result1['duration'] - result2['duration'])
        if duration_diff < 0.1 and result1['duration'] < 1.0:  # 都很短且时长接近
            return True
        
        return False

class SoundEffectManager:
    def __init__(self, sound_library_path: str):
        self.library_path = Path(sound_library_path)
        # 每个库使用独立 persist 目录，并生成合法 collection 名称
        # 使用绝对路径确保数据持久化位置固定
        base_dir = paths.project_root()

        # 使用路径哈希来避免同名文件夹冲突
        try:
            # 尝试获取绝对路径的哈希
            abs_path = str(self.library_path.resolve())
        except Exception:
            abs_path = str(self.library_path)
        path_hash = stable_hash(abs_path)[:8]
        safe_folder_name = f"{self.library_path.name}_{path_hash}"

        self.persist_directory = base_dir / "chroma_db" / safe_folder_name
        self.persist_directory.mkdir(parents=True, exist_ok=True)

        collection_name = f"sound_effects_{safe_folder_name}"
        # 仅创建一次 searcher，传入 collection_name
        self.searcher = SoundEffectSearch(str(self.persist_directory), collection_name)

        self.features_file = self.library_path / "features.npy"
        self.scaler_file = self.library_path / "scaler.pkl"
        self.metadata_file = self.library_path / "metadata.json"
        self.metadata = {}

        self.load_metadata()
        self._recover_scaler()

    def _recover_scaler(self):
        """恢复特征标准化器：优先磁盘缓存，否则用特征缓存重新 fit。

        必须在任何搜索发生前调用，保证 searcher.is_fitted 为真且与建库时一致。
        """
        scaler = self.load_scaler_cache()
        if scaler is not None:
            self.searcher.scaler = scaler
            self.searcher.is_fitted = True
            logger.info("已恢复标准化器缓存")
            return
        feature_vectors = self.load_feature_cache()
        if feature_vectors:
            self.searcher.fit_scaler(feature_vectors)
            # 回写缓存，下次启动可直接命中
            if self.searcher.is_fitted:
                self.save_scaler_cache(self.searcher.scaler)
                logger.info("无标准化器缓存，已用特征缓存重新训练并回写")
    
    def load_metadata(self):
        """加载音效元数据"""
        try:
            if self.metadata_file.exists():
                with open(self.metadata_file, 'r', encoding='utf-8') as f:
                    self.metadata = json.load(f)
                logger.info(f"加载元数据: {len(self.metadata)} 个音效")
            else:
                self.metadata = {}
                logger.info("未找到元数据文件，将创建新文件")
        except Exception as e:
            logger.error(f"加载元数据失败: {e}")
            self.metadata = {}
    
    def save_metadata(self):
        """保存音效元数据"""
        try:
            with open(self.metadata_file, 'w', encoding='utf-8') as f:
                json.dump(self.metadata, f, ensure_ascii=False, indent=2)
            logger.info("元数据保存成功")
        except Exception as e:
            logger.error(f"保存元数据失败: {e}")


    def _relpath_in_library(self, abs_path: str):
        """返回文件相对本库的相对路径；不属于本库则返回 None。"""
        try:
            return str(Path(abs_path).relative_to(self.library_path))
        except Exception:
            return None

    def owns(self, abs_path: str) -> bool:
        """该文件是否属于本库（且有元数据）。"""
        rel = self._relpath_in_library(abs_path)
        return rel is not None and rel in self.metadata

    def _delete_vectors_for_path(self, abs_path: str):
        """删除某文件对应的所有向量：稳定 ID + 兜底按 document 匹配。"""
        try:
            self.searcher.collection.delete(ids=[stable_sound_id(abs_path)])
        except Exception as e:
            logger.warning(f"按 ID 删除向量失败: {e}")
        # 兜底：清理历史遗留的、用随机 hash 写入的同路径向量
        try:
            all_docs = self.searcher.collection.get()
            stale = [
                _id
                for doc, _id in zip(all_docs.get('documents', []), all_docs.get('ids', []))
                if doc == abs_path
            ]
            if stale:
                self.searcher.collection.delete(ids=stale)
        except Exception as e:
            logger.warning(f"按 document 兜底删除向量失败: {e}")

    def delete_sound(self, abs_path: str) -> bool:
        """删除一个音效的物理文件、元数据与向量。返回是否处理了本库的记录。"""
        rel = self._relpath_in_library(abs_path)
        if rel is None or rel not in self.metadata:
            return False
        try:
            if os.path.exists(abs_path):
                os.remove(abs_path)
        except Exception as e:
            logger.warning(f"删除物理文件失败: {abs_path}, {e}")
            return False
        self._delete_vectors_for_path(abs_path)
        self.metadata.pop(rel, None)
        self.save_metadata()
        return True

    def rename_sound(self, old_abs_path: str, new_abs_path: str) -> bool:
        """重命名音效文件并同步元数据与向量。调用方负责保证目标文件名合法。"""
        rel = self._relpath_in_library(old_abs_path)
        if rel is None or rel not in self.metadata:
            return False
        os.rename(old_abs_path, new_abs_path)
        # 先删旧向量，再迁移元数据，最后用新路径重新入库
        self._delete_vectors_for_path(old_abs_path)
        meta = self.metadata.pop(rel)
        new_rel = self._relpath_in_library(new_abs_path)
        meta['filename'] = Path(new_abs_path).name
        meta['relative_path'] = new_rel
        self.metadata[new_rel] = meta
        self.save_metadata()
        self.searcher.add_sound_effect(new_abs_path, meta)
        return True

    def update_category(self, abs_path: str, new_category: str) -> bool:
        """更新某音效的分类并重建其向量元数据。"""
        rel = self._relpath_in_library(abs_path)
        if rel is None or rel not in self.metadata:
            return False
        self.metadata[rel]['category'] = new_category
        self.save_metadata()
        self._delete_vectors_for_path(abs_path)
        self.searcher.add_sound_effect(abs_path, self.metadata[rel])
        return True

    
    def get_audio_duration(self, audio_path: str) -> float:
        """获取音频时长"""
        try:
            info = sf.info(audio_path)
            if info.samplerate and info.frames:
                return float(info.frames) / float(info.samplerate)
        except Exception:
            pass
        return 0.0
    
    def scan_audio_files(self) -> List[Path]:
        """扫描音频文件"""
        audio_extensions = {'.wav', '.mp3', '.flac', '.aiff', '.m4a', '.ogg'}
        audio_files = []
        
        for ext in audio_extensions:
            audio_files.extend(self.library_path.rglob(f'*{ext}'))
            audio_files.extend(self.library_path.rglob(f'*{ext.upper()}'))
        
        return audio_files
    
    def auto_generate_metadata(self, audio_file: Path) -> Dict[str, Any]:
        """为音频文件自动生成基础元数据"""
        relative_path = str(audio_file.relative_to(self.library_path))
        
        # 基础分类猜测（根据文件夹名称）
        category = audio_file.parent.name if audio_file.parent != self.library_path else "未分类"
        
        # 基础标签（根据文件名）
        filename = audio_file.stem.lower()
        tags = [filename, category]
        
        # 加载自定义标签
        base_dir = paths.project_root()
        config_path = base_dir / "sound_keywords.json"
        if os.path.exists(config_path):
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    sound_keywords = json.load(f)
            except Exception:
                sound_keywords = {
            '爆炸': ['爆炸', '冲击', 'boom', 'blast', 'explosion'],
            '动物': ['动物', '叫声', 'animal', 'dog', 'cat', 'bird'],
            '车辆': ['车辆', '引擎', 'vehicle', 'car', 'engine'],
            '自然': ['自然', '环境', 'nature', 'wind', 'rain'],
            '电子': ['电子', '科技', 'electronic', 'synth', 'beep'],
            '机械': ['机械', '机器', 'mechanical', 'machine'],
            '人声': ['人声', '说话', 'human', 'voice', 'speech']
        }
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
        
        # 添加常见音效标签
        
        
        for keyword, tag_list in sound_keywords.items():
            if any(tag in filename for tag in tag_list):
                tags.extend(tag_list)
                category = keyword
                break
        
        duration = self.get_audio_duration(str(audio_file))
        
        return {
            'category': category,
            'tags': list(set(tags)),  # 去重
            'duration': duration,
            'filename': audio_file.name,
            'file_size': audio_file.stat().st_size,
            'relative_path': relative_path
        }
    
    def load_feature_cache(self):
        """加载特征缓存"""
        if self.features_file.exists():
            try:
                return np.load(self.features_file, allow_pickle=True).tolist()
            except Exception as e:
                logger.warning(f"加载特征缓存失败: {e}")
        return []

    def save_feature_cache(self, feature_vectors):
        """保存特征缓存"""
        try:
            old_vectors = self.load_feature_cache()
            all_vectors = old_vectors + feature_vectors
            np.save(self.features_file, np.array(all_vectors))
        except Exception as e:
            logger.warning(f"保存特征缓存失败: {e}")

    def load_scaler_cache(self):
        """加载标准化器缓存"""
        if self.scaler_file.exists():
            try:
                with open(self.scaler_file, "rb") as f:
                    scaler = pickle.load(f)
                return scaler
            except Exception as e:
                logger.warning(f"加载标准化器缓存失败: {e}")
        return None

    def save_scaler_cache(self, scaler):
        """保存标准化器缓存"""
        try:
            with open(self.scaler_file, "wb") as f:
                 pickle.dump(scaler, f)
        except Exception as e:
            logger.warning(f"保存标准化器缓存失败: {e}")

    def index_sound_library(self, regenerate: bool = False, progress_callback=None):
        try:
            audio_files = self.scan_audio_files()
            total_files = len(audio_files)
            logger.info(f"找到 {total_files} 个音频文件")

            feature_vectors = self.load_feature_cache() if not regenerate else []
            new_files = []
            processed = 0

            # 优化：一次性获取所有已存在的文档ID，避免循环查询数据库
            try:
                existing_docs = set(self.searcher.collection.get()['documents'])
            except Exception:
                existing_docs = set()

            # 只处理未索引的文件
            files_to_process = []
            for audio_file in audio_files:
                relative_path = str(audio_file.relative_to(self.library_path))
                abs_path_str = str(audio_file)
                
                in_meta = relative_path in self.metadata
                in_db = abs_path_str in existing_docs
                
                # 如果强制重新生成，或者不在元数据中，或者不在数据库中，则需要处理
                if regenerate or (not in_meta) or (not in_db):
                    files_to_process.append(audio_file)

            def process_file(audio_file):
                metadata = self.auto_generate_metadata(audio_file)
                features = self.searcher.extract_audio_features(str(audio_file))
                return (str(audio_file), metadata, features)

            # 并发处理（第一阶段：特征和元数据）
            with concurrent.futures.ThreadPoolExecutor(max_workers=24) as executor:
                futures = {executor.submit(process_file, f): f for f in files_to_process}
                for future in concurrent.futures.as_completed(futures):
                    audio_path, metadata, features = future.result()
                    relative_path = str(Path(audio_path).relative_to(self.library_path))
                    self.metadata[relative_path] = metadata
                    new_files.append((audio_path, metadata, features))
                    feature_vectors.append(features)
                    processed += 1
                    if progress_callback:
                        # 第一阶段进度：0~50%
                        percent = int(processed / (2 * total_files) * 100)
                        progress_callback(percent)

            self.save_feature_cache(feature_vectors)

            # 标准化器缓存
            scaler = self.load_scaler_cache() if not regenerate else None
            if scaler:
                self.searcher.scaler = scaler
                self.searcher.is_fitted = True
            else:
                if feature_vectors:
                    self.searcher.fit_scaler(feature_vectors)
                    self.save_scaler_cache(self.searcher.scaler)

            # 添加到搜索库（第二阶段：入库）
            success_count = 0
            for idx, (audio_path, metadata, features) in enumerate(new_files):
                if self.searcher.add_sound_effect(audio_path, metadata, features):
                    success_count += 1
                if progress_callback:
                    # 第二阶段进度：50%~100%
                    percent = int((processed + idx + 1) / (2 * total_files) * 100)
                    progress_callback(percent)

            self.save_metadata()
            total_count = self.searcher.collection.count()
            logger.info(f"索引完成: {success_count}/{len(new_files)} 个新音效已添加，总计 {total_count} 个音效")
            return total_count

        except Exception as e:
            logger.error(f"索引音效库失败: {e}")
            return 0
    
    def is_indexed(self) -> bool:
        """检查音效库是否已经索引"""
        try:
            count = self.searcher.collection.count()
            return count > 0
        except Exception:
            return False
    
    def search_by_example(self, query_audio_path: str, top_k: int = 10, category: str = None):
        """通过示例音频搜索"""
        return self.searcher.search_similar(query_audio_path, top_k, category, similarity_threshold=0.2)
    
        # -------- 文本匹配辅助 ----------
    @staticmethod
    def _tokenize_query(query: str):
        """将查询文本切词；优先 jieba，否则按常见分隔符切。至少保留原串"""
        q = (query or "").strip()
        if not q:
            return []
        tokens = []
        if jieba:
            try:
                tokens = [t.strip() for t in jieba.lcut(q) if t.strip()]
            except Exception:
                tokens = []
        if not tokens:
            tokens = [t for t in re.split(r"[,\s;，、/\\]+", q) if t]
        # 保留原串，提高短词召回
        if q not in tokens:
            tokens.append(q)
        # 去重并统一为小写
        dedup = []
        seen = set()
        for t in tokens:
            tl = t.lower()
            if tl and tl not in seen:
                seen.add(tl)
                dedup.append(tl)
        return dedup

    @staticmethod
    def _fuzzy_ratio(a: str, b: str) -> float:
        """字符串相似度 0..1；有 rapidfuzz 用 token_set_ratio，否则退回子串匹配"""
        a = (a or "").lower()
        b = (b or "").lower()
        if not a or not b:
            return 0.0
        if fuzz:
            try:
                # 对中文/多词更稳的组合：token_set_ratio 优先，其次 partial_ratio
                r1 = fuzz.token_set_ratio(a, b) / 100.0
                r2 = fuzz.partial_ratio(a, b) / 100.0
                return max(r1, r2)
            except Exception:
                pass
        # 退化：包含=1.0；否则按公共子串长度的简易比例
        if a in b or b in a:
            return 1.0
        # 简易最长公共子串近似（避免引入额外依赖）
        for n in range(min(len(a), len(b)), 1, -1):
            if any(a[i:i+n] in b for i in range(len(a)-n+1)):
                return n / max(len(a), len(b))
        return 0.0

    @classmethod
    def _best_token_sim(cls, tokens, target: str) -> float:
        """tokens 对单一 target 的最佳相似度"""
        t = (target or "").lower()
        if not tokens or not t:
            return 0.0
        return max(cls._fuzzy_ratio(tok, t) for tok in tokens)

    
    
    
    
    def search_by_text(self, text_query: str, top_k: int = 10, category: str = None):
        """通过文本描述搜索：多关键词 + 模糊匹配（rapidfuzz 可选）"""
        try:
            tokens = self._tokenize_query(text_query)
            if not tokens:
                return []
            matching_sounds = []
            min_threshold = 0.15  # 分数低于此阈值的忽略（0..1）

            # 1) 有元数据：正常路径
            if self.metadata:
                for relative_path, meta in self.metadata.items():
                    category_val = str(meta.get('category', '')).lower()
                    # 分类过滤（若传入 category，则要求包含该类别关键词）
                    if category:
                        if self._best_token_sim([category.lower()], category_val) < 0.7:
                            continue

                    sim = self.calculate_text_similarity(text_query, meta)
                    if sim < min_threshold:
                        continue

                    matching_sounds.append({
                        'path': str(self.library_path / relative_path),
                        'category': meta.get('category', '未知'),
                        'tags': meta.get('tags', []),
                        'duration': meta.get('duration', 0),
                        'similarity': sim
                    })
            else:
                # 2) 无元数据：按文件系统兜底（文件名/父文件夹名）
                audio_exts = {'.wav', '.mp3', '.flac', '.aiff', '.m4a', '.ogg'}
                for p in self.library_path.rglob("*"):
                    if not (p.is_file() and p.suffix.lower() in audio_exts):
                        continue
                    # 猜测分类：父文件夹名；根目录则“未分类”
                    cat_guess = p.parent.name if p.parent != self.library_path else "未分类"
                    # 构造最小 meta 以复用相似度计算
                    meta = {
                        'category': cat_guess,
                        'tags': [p.stem, cat_guess],
                        'filename': p.name,
                        'path': str(p),
                    }
                    # 分类过滤（与有元数据一致）
                    if category:
                        if self._best_token_sim([category.lower()], cat_guess.lower()) < 0.7:
                            continue

                    sim = self.calculate_text_similarity(text_query, meta)
                    if sim < min_threshold:
                        continue

                    matching_sounds.append({
                        'path': str(p),
                        'category': cat_guess,
                        'tags': meta['tags'],
                        'duration': self.get_audio_duration(str(p)),
                        'similarity': sim
                    })

            matching_sounds.sort(key=lambda x: x['similarity'], reverse=True)
            return matching_sounds[:top_k]
        except Exception as e:
            logger.error(f"文本搜索失败: {e}")
            return []
    
    def calculate_text_similarity(self, query: str, meta: dict) -> float:
        """
        文本相似度 0..1：
        - 多关键词：query 分词后逐个与字段做模糊匹配，取最佳值
        - 权重：分类0.3、标签0.3、文件名0.4
        - 额外加成：分类完全等于或以关键词开头时给予最多 +0.05 的微调
        """
        tokens = self._tokenize_query(query)
        if not tokens:
            return 0.0

        # 字段值
        category = str(meta.get('category', '')).lower()
        filename = str(meta.get('filename', '')).lower()
        tags = [t.lower() for t in (meta.get('tags', []) or []) if isinstance(t, str)]
        tags_join = " ".join(tags) if tags else ""

        # 各字段最佳相似度
        cat_sim = self._best_token_sim(tokens, category)
        tag_sim = self._best_token_sim(tokens, tags_join)
        file_sim = self._best_token_sim(tokens, filename)

        # 额外微调：分类开头/等于 优先
        boost = 0.0
        for tok in tokens:
            if not tok:
                continue
            if category == tok:
                boost = max(boost, 0.03)
            elif category.startswith(tok):
                boost = max(boost, 0.03)

        score = 0.3 * cat_sim + 0.3 * tag_sim + 0.4 * file_sim + boost
        return max(0.0, min(1.0, score))
    
    def get_categories(self) -> List[str]:
        """获取所有分类"""
        categories = set()
        for meta in self.metadata.values():
            categories.add(meta.get('category', '未知'))
        return sorted(list(categories))
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        try:
            total_files = self.searcher.collection.count()
            categories = self.get_categories()
            total_duration = sum(meta.get('duration', 0) for meta in self.metadata.values())
            
            return {
                'total_files': total_files,
                'categories': categories,
                'total_categories': len(categories),
                'total_duration': total_duration
            }
        except Exception as e:
            logger.error(f"获取统计信息失败: {e}")
            return {
                'total_files': 0,
                'categories': [],
                'total_categories': 0,
                'total_duration': 0
            }