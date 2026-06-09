"""AudioManageTool 打包脚本。

使用仓库内已维护的 build/AudioPool.spec 构建单文件 exe，不再内联生成 spec
（避免 spec 内容两处重复、容易漂移）。

用法：
    python build/build_advanced.py
"""
import subprocess
import sys
from pathlib import Path

BUILD_DIR = Path(__file__).resolve().parent
REPO_ROOT = BUILD_DIR.parent
SPEC_FILE = BUILD_DIR / "AudioPool.spec"
REQUIREMENTS = REPO_ROOT / "requirements.txt"


def install_dependencies():
    """安装运行期依赖与 PyInstaller。"""
    print("正在安装依赖...")
    cmds = [
        [sys.executable, "-m", "pip", "install", "-r", str(REQUIREMENTS)],
        [sys.executable, "-m", "pip", "install", "pyinstaller>=6.0"],
    ]
    for cmd in cmds:
        try:
            subprocess.check_call(cmd)
        except subprocess.CalledProcessError as e:
            print(f"✗ 安装失败: {e}")


def build_executable():
    """使用 spec 文件构建可执行文件。"""
    print("正在构建可执行文件...")
    try:
        subprocess.check_call(
            [sys.executable, "-m", "PyInstaller", str(SPEC_FILE), "--clean"],
            cwd=str(BUILD_DIR),
        )
        print("✓ 构建成功！")
        dist_path = BUILD_DIR / "dist"
        if dist_path.exists():
            print(f"✓ 输出位置: {dist_path / 'AudioPool.exe'}")
    except subprocess.CalledProcessError as e:
        print(f"✗ 构建失败: {e}")


def main():
    print("AudioManageTool 打包程序")
    print("=" * 50)
    install_dependencies()
    build_executable()
    print("\n打包完成。可执行文件位于 build/dist/AudioPool.exe")


if __name__ == "__main__":
    main()
