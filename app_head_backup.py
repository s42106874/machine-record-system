"""
機台紀錄系統 - CustomTkinter 桌面版 v4 (效能優化版)
"""
import ctypes
import sys
import os
from pathlib import Path

# Windows DPI 修復
if sys.platform == 'win32':
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except:
        pass

# --- 專業路徑定位 (支援單一執行檔模式與網路磁碟) ---
if getattr(sys, 'frozen', False):
    # 如果是打包後的 exe，定位到 exe 所在的 Z 槽資料夾
    BASE_DIR = Path(sys.executable).parent
else:
    # 如果是開發環境
    BASE_DIR = Path(__file__).parent
# ---------------------------------------------------

import customtkinter as ctk
import tkinter as tk
from tkinter import filedialog, messagebox
from tkcalendar import DateEntry
from PIL import Image
import shutil
from datetime import datetime
from functools import lru_cache
import time

from database import init_db, add_record, get_records, delete_record, update_record, get_records_count

DATA_DIR = BASE_DIR / "data"
STORAGE_DIR = DATA_DIR / "紀錄檔案" 
DATA_DIR.mkdir(exist_ok=True)
STORAGE_DIR.mkdir(exist_ok=True)

# 保留變數名稱以維持相容性
UPLOADS_DIR = STORAGE_DIR / "其他" / "uploads"
FILES_DIR = STORAGE_DIR / "其他" / "files"

def get_storage_path(record_type, date_str, filename):
    """取得分類儲存路徑: 紀錄檔案/類型/YYYY-MM/檔名"""
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        month_dir = dt.strftime("%Y-%m")
    except:
        month_dir = datetime.now().strftime("%Y-%m")
    
    target_dir = STORAGE_DIR / record_type / month_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    return target_dir / filename

@lru_cache(maxsize=1024)
def find_file(filename, record_type=None, date_str=None):
    """智慧尋找檔案位置 (使用 lru_cache 減少磁碟 IO)"""
    # 1. 檢查新的分類儲存
    if record_type and date_str:
        organized_path = get_storage_path(record_type, date_str, filename)
        if organized_path.exists(): return organized_path
    
    # 2. 檢查舊的扁平目錄
    p1 = UPLOADS_DIR / filename
    if p1.exists(): return p1
    p2 = FILES_DIR / filename
    if p2.exists(): return p2
    
    return None

init_db()

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

COLORS = {
    "delivery": "#10b981",
    "exchange": "#f59e0b",
    "scrap": "#ef4444",
    "primary": "#6366f1",
    "bg_dark": "#1a1a2e",
    "bg_card": "#16213e",
    "text": "#ffffff",
    "text_secondary": "#94a3b8"
}

IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.jfif', '.bmp'}

class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        self.title("機台紀錄系統")
        # ... 後續代碼保持不變 ...
