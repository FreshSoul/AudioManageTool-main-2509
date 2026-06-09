@echo off
chcp 65001
echo ========================================
echo       音效搜索工具 - 安装程序
echo ========================================
echo.

echo 正在准备安装...
if not exist "sound_library" (
    mkdir "sound_library"
    echo 创建本地音效库目录: sound_library
)

if not exist "chroma_db" (
    mkdir "chroma_db" 
    echo 创建索引目录: chroma_db
)

echo.
echo 安装完成！
echo.
echo 使用说明：
echo 
echo 1. 运行 SoundSearchTool.exe后继续添加音效库
echo 2. 点击"添加音效库"
echo 3. 入库失败请“扫描”
echo.
pause
