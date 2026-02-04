import sqlite3
import pandas as pd
import shutil
import os
import re
from pathlib import Path
from datetime import datetime

# ===== 設定路徑 =====
OLD_DATA_ROOT = Path(r"C:\Users\Jack_Liu\Downloads\舊資料")
PROJECT_ROOT = Path(r"c:\Users\Jack_Liu\Desktop\APP\Code\Py\交機、換機、報廢紀錄系統")
DB_PATH = PROJECT_ROOT / "data" / "records.db"
STORAGE_ROOT = PROJECT_ROOT / "data" / "紀錄檔案"

def get_storage_path(record_type, date_str, filename):
    """取得分類儲存路徑: 紀錄檔案/類型/YYYY-MM/檔名"""
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        month_dir = dt.strftime("%Y-%m")
    except:
        month_dir = datetime.now().strftime("%Y-%m")
    
    target_dir = STORAGE_ROOT / record_type / month_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    return target_dir / filename

def get_db_connection():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn

def migrate_exchange_xlsx():
    excel_path = OLD_DATA_ROOT / "換機紀錄.xlsx"
    if not excel_path.exists():
        print(f"找不到 Excel: {excel_path}")
        return 0

    print("--- 開始匯入換機紀錄 (Excel) ---")
    df = pd.read_excel(excel_path)
    conn = get_db_connection()
    cursor = conn.cursor()
    
    count = 0
    for _, row in df.iterrows():
        dept = str(row.iloc[0]) if pd.notna(row.iloc[0]) else ""
        user = str(row.iloc[1]) if pd.notna(row.iloc[1]) else ""
        old_id = str(row.iloc[2]) if pd.notna(row.iloc[2]) else ""
        new_id = str(row.iloc[3]) if pd.notna(row.iloc[3]) else ""
        
        raw_date = row.iloc[4]
        if pd.notna(raw_date):
            if isinstance(raw_date, datetime):
                r_date = raw_date.strftime("%Y-%m-%d")
            else:
                r_date = str(raw_date)[:10]
        else:
            r_date = "2024-01-01"
            
        notes_parts = []
        if dept or user: notes_parts.append(f"人員: {dept}/{user}")
        if old_id: notes_parts.append(f"舊機: {old_id}")
        
        # 額外欄位 (機發信, Unnamed: 6, 備註)
        for i in range(5, len(row)):
            val = row.iloc[i]
            if pd.notna(val) and str(val).lower() != "nan":
                notes_parts.append(str(val))
        
        notes = "\n".join(notes_parts)
        
        cursor.execute("""
            INSERT INTO records (record_type, record_date, asset_id, notes, photo_paths, file_paths)
            VALUES (?, ?, ?, ?, ?, ?)
        """, ("換機", r_date, new_id, notes, "", ""))
        count += 1

    conn.commit()
    conn.close()
    print(f"匯入完成: {count} 筆")
    return count

def migrate_folder_records(folder_name, record_type):
    folder_path = OLD_DATA_ROOT / folder_name
    if not folder_path.exists():
        print(f"找不到目錄: {folder_path}")
        return 0

    print(f"--- 開始匯入 {record_type} 紀錄 (資料夾: {folder_name}) ---")
    conn = get_db_connection()
    cursor = conn.cursor()

    # 這裡我們按檔名分組，例如 P3000811.msg, P3000811.jfif 算同一筆
    files_by_asset = {}
    for f in folder_path.glob("*"):
        if f.is_dir(): continue
        # 提取資產編號 (假設檔名前段是 ID，如 P3000811)
        match = re.match(r"^([A-Z0-9]+)", f.stem, re.I)
        asset_id = match.group(1) if match else "Unknown"
        
        if asset_id not in files_by_asset:
            files_by_asset[asset_id] = []
        files_by_asset[asset_id].append(f)

    count = 0
    IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.jfif', '.bmp'}

    for asset_id, files in files_by_asset.items():
        # 文件與照片分類
        photos = []
        attachments = []
        
        # 使用檔案的修改日期作為紀錄日期 (或者從檔名解析，如果有的話)
        # 這裡簡單取第一個檔案的日期
        mtime = files[0].stat().st_mtime
        r_date = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d")
        
        for f in files:
            # 檔名清理
            clean_name = f.name
            target = get_storage_path(record_type, r_date, clean_name)
            
            try:
                shutil.copy2(f, target)
                if f.suffix.lower() in IMAGE_EXTS:
                    photos.append(clean_name)
                else:
                    attachments.append(clean_name)
            except Exception as e:
                print(f"處理檔案 {f.name} 出錯: {e}")

        cursor.execute("""
            INSERT INTO records (record_type, record_date, asset_id, notes, photo_paths, file_paths)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (record_type, r_date, asset_id, f"匯入自舊資料: {folder_name}", ",".join(photos), ",".join(attachments)))
        count += 1

    conn.commit()
    conn.close()
    print(f"匯入完成: {count} 筆")
    return count

if __name__ == "__main__":
    # 先備份，然後重新建立/清理資料庫（選擇性）
    print("啟動完整匯入程序...")
    STORAGE_ROOT.mkdir(exist_ok=True)
    
    c1 = migrate_exchange_xlsx()
    c2 = migrate_folder_records("交機紀錄", "交機")
    c3 = migrate_folder_records("報廢記錄", "報廢")
    
    print(f"\n全部完成！共匯入 {c1+c2+c3} 筆資料。")
