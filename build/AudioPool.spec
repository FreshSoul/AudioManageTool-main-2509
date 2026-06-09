# -*- mode: python ; coding: utf-8 -*-
"""AudioManageTool 打包配置（唯一 spec）。

从 build/ 目录运行：
    cd build
    pyinstaller AudioPool.spec --clean

入口 run.py 会把 src/ 加入路径并启动 app 包；PyInstaller 沿 import 自动收集
app 包全部子模块，无需再把单个 .py 文件作为 datas 手动打包。
"""
import sys
from pathlib import Path

block_cipher = None

# 仓库根目录（spec 在 build/ 下，上一级即根）
REPO_ROOT = Path(SPECPATH).resolve().parent
SRC_DIR = REPO_ROOT / "src"
APP_DIR = SRC_DIR / "app"


def get_chromadb_paths():
    """收集 chromadb 运行所需的数据文件。"""
    import chromadb
    chroma_path = Path(chromadb.__file__).parent
    data_files = [
        'telemetry/product/posthog.py',
        'db/impl/sqlite.py',
        'db/impl/sqlite_pool.py',
        'segment/impl/manager/local.py',
        'segment/impl/vector/local_persistent_hnsw.py',
        'segment/impl/metadata/local.py',
        'utils/embedding_functions.py',
    ]
    paths = []
    for file in data_files:
        full_path = chroma_path / file
        if full_path.exists():
            paths.append((str(full_path), str(Path('chromadb') / Path(file).parent)))
    return paths


a = Analysis(
    [str(REPO_ROOT / 'run.py')],
    pathex=[str(SRC_DIR)],
    binaries=[],
    datas=[
        # 图标资源（打到解包根目录，与 paths.resource_path 的冻结态一致）
        (str(APP_DIR / 'Dog.png'), '.'),
        (str(APP_DIR / 'Dog.ico'), '.'),
        # chromadb 数据文件
        *get_chromadb_paths(),
    ],
    hiddenimports=[
        # 应用包
        'app',
        'app.main',
        'app.paths',
        'app.core.sound_manager',
        'app.audio.preview_player',
        'app.ui.theme',
        'app.ui.widgets',
        # chromadb 相关
        'chromadb',
        'chromadb.telemetry',
        'chromadb.telemetry.product',
        'chromadb.telemetry.product.posthog',
        'chromadb.db',
        'chromadb.api.rust',
        'chromadb.db.impl',
        'chromadb.db.impl.sqlite',
        'chromadb.db.impl.sqlite_pool',
        'chromadb.segment',
        'chromadb.segment.impl',
        'chromadb.segment.impl.manager',
        'chromadb.segment.impl.manager.local',
        'chromadb.segment.impl.vector',
        'chromadb.segment.impl.vector.local_persistent_hnsw',
        'chromadb.segment.impl.metadata',
        'chromadb.segment.impl.metadata.local',
        'chromadb.utils',
        'chromadb.utils.embedding_functions',
        # 其他依赖
        'librosa',
        'numpy',
        'sklearn',
        'sklearn.preprocessing',
        'sklearn.utils._weight_vector',
        'soundfile',
        'sounddevice',
        'resampy',
        'tkinterdnd2',
        'jieba',
        'rapidfuzz',
        'sqlite3',
        # 隐式导入
        'pkg_resources',
        'setuptools',
    ],
    hookspath=[str(REPO_ROOT / 'build')],
    hooksconfig={
        'chromadb': {
            'hiddenimports': [
                'chromadb.telemetry.product.posthog',
                'chromadb.db.impl.sqlite',
                'chromadb.db.impl.sqlite_pool',
            ]
        }
    },
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='AudioPool',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    icon=str(APP_DIR / 'Dog.ico'),
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    onefile=True,
)
