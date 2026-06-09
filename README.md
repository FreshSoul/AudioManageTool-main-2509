# AudioManageTool

一个用于管理、索引和搜索本地音效库的桌面工具。程序读取本地音频文件，提取声学特征，使用 ChromaDB 建立本地向量索引，并通过 Tkinter 图形界面进行检索、预览和整理。

## 功能

- 管理多个本地音效库路径，每个库独立索引
- 对音频文件建立 68 维声学特征索引（以音搜音）
- 支持关键词 / 标签 / 模糊文本搜索（中文分词 + rapidfuzz）
- 内置流式音频预览播放器：波形显示、AB 循环、变速变调、声道自适配
- 支持拖拽（拖入查询文件、拖出结果文件到外部程序）
- 支持 PyInstaller 打包为单文件 exe

## 工作原理

1. **建索引**：`librosa` 提取每个音频的 68 维特征（MFCC、频谱质心/带宽/滚降、过零率、RMS、色度、节奏、频谱对比度），用 `StandardScaler` 归一化后存入 ChromaDB（HNSW / L2 距离）。
2. **以音搜音**：查询音频走同一特征流程，在向量库中检索最近邻，再用「归一化距离 + 指数衰减 + 排名」三方法融合重打分。
3. **文本搜音**：对元数据（分类 / 标签 / 文件名）做分词后的模糊匹配。

> 标识符（向量 ID、集合名、波形缓存键）一律使用 `stable_hash`（MD5）而非内置 `hash()`，以保证跨进程、跨会话的确定性——否则重启后将无法定位旧数据。

## 环境要求

- Windows
- Python 3.10 或更高版本

## 安装与运行

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python .\run.py
```

首次运行后，程序会在项目根目录生成本地配置和索引数据（`chroma_db/`、`.wave_cache/` 及各库内的 `metadata.json` / `features.npy` / `scaler.pkl`）。这些文件包含本机路径或运行缓存，已加入 `.gitignore`，不会提交到 Git。

## 本地配置

如需预先配置音效库路径，可以复制示例文件：

```powershell
Copy-Item .\library_paths.example.json .\library_paths.json
```

然后编辑 `library_paths.json`，写入你的本地音效库目录。

## 开发

安装开发依赖并运行测试与静态检查：

```powershell
pip install -e ".[dev]"
pytest          # 运行核心逻辑单元测试
ruff check src  # 静态检查
```

测试只覆盖纯逻辑（哈希稳定性、集合名清洗、文本相似度、特征维度不变量），不依赖 GUI 与音频硬件。

## 项目结构

```
run.py                       # 启动器：python run.py
src/
  app/
    main.py                  # Tkinter 界面与交互（UI 入口）
    paths.py                 # 项目根 / 资源路径的集中解析
    core/
      sound_manager.py       # 特征提取、向量检索、增删改服务层
    audio/
      preview_player.py      # 基于 sounddevice 的流式预览播放器
    ui/
      theme.py               # ttk 主题样式
      widgets.py             # 可复用控件
build/
  AudioPool.spec             # PyInstaller 打包配置（唯一）
  build_advanced.py          # 打包脚本
  hook-chromadb.py           # chromadb 打包钩子
tests/                       # 核心逻辑单元测试
```

> 所有运行期数据（`chroma_db/`、`library_paths.json`、`.wave_cache/` 等）始终位于
> **仓库根目录**，由 `app/paths.py` 的 `project_root()` 统一解析，不随源码目录层级变化。


## 打包

```powershell
python .\build\build_advanced.py
```

打包输出、索引数据库、缓存和本机配置均已加入 `.gitignore`。
