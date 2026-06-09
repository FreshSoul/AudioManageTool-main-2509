from PyInstaller.utils.hooks import collect_submodules, collect_data_files

hiddenimports = collect_submodules('chromadb') + collect_submodules('duckdb')
datas = collect_data_files('chromadb') + collect_data_files('duckdb')