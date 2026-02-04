import PyInstaller.__main__
import os
import shutil
from pathlib import Path

# 專案名稱
APP_NAME = "機台紀錄系統"
MAIN_SCRIPT = "app.py"

def build():
    # 確保當前目錄正確
    base_path = Path(__file__).parent
    
    # 準備打包參數
    params = [
        MAIN_SCRIPT,
        f'--name={APP_NAME}',
        '--noconfirm',
        '--onedir',             # 改回資料夾模式 (啟動速度最快: 2-5秒)
        '--windowed',           # 不要出現黑色命令視窗
        '--collect-all=customtkinter',
        '--collect-all=tkcalendar',
        '--clean',
    ]
    
    # 如果有圖示檔案
    if (base_path / "LOGO.ico").exists():
        params.append(f'--icon=LOGO.ico')

    print(f"正在打包 {APP_NAME}...")
    PyInstaller.__main__.run(params)

    # 建立必要的資料夾結構
    dist_path = base_path / "dist" / APP_NAME
    (dist_path / "data").mkdir(exist_ok=True)
    (dist_path / "data" / "records.db").touch(exist_ok=True) # 建立初始資料庫
    (dist_path / "data" / "紀錄檔案").mkdir(exist_ok=True)

    print("\n--- 打包完成 ---")
    print(f"請將此資料夾複製到雲端：{dist_path.absolute()}")
    print("使用者只需點擊該資料夾內的 機台紀錄系統.exe 即可使用。")

if __name__ == "__main__":
    # 確保安裝了 PyInstaller
    os.system("pip install pyinstaller")
    build()
