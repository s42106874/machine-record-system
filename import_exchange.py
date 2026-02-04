import sqlite3
import pandas as pd
from pathlib import Path
from datetime import datetime

# 設定
EXCEL_PATH = r"C:\Users\Jack_Liu\Downloads\舊資料\換機紀錄.xlsx"
DB_PATH = Path(r"c:\Users\Jack_Liu\Desktop\APP\Code\Py\交機、換機、報廢紀錄系統\data\records.db")

def import_exchange():
    if not Path(EXCEL_PATH).exists():
        print(f"找不到 Excel: {EXCEL_PATH}")
        return

    # 讀取 Excel
    df = pd.read_excel(EXCEL_PATH)
    
    # 資料庫連線
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    
    count = 0
    print(f"開始從 Excel 匯入換機紀錄...")

    for _, row in df.iterrows():
        # 欄位對應 (依據先前觀察的結構)
        # 部門;帳號;舊機名稱;新機名稱;日期;備註;交機發信;Unnamed: 6
        # 注意：實際欄位名稱可能包含肉眼看不見的空格，我們用位置索引較安全
        
        dept = str(row.iloc[0]) if pd.notna(row.iloc[0]) else ""
        user = str(row.iloc[1]) if pd.notna(row.iloc[1]) else ""
        old_id = str(row.iloc[2]) if pd.notna(row.iloc[2]) else ""
        new_id = str(row.iloc[3]) if pd.notna(row.iloc[3]) else ""
        
        # 處理日期 (第 5 欄)
        raw_date = row.iloc[4]
        if pd.notna(raw_date):
            if isinstance(raw_date, datetime):
                r_date = raw_date.strftime("%Y-%m-%d")
            else:
                r_date = str(raw_date)[:10]
        else:
            r_date = "2024-01-01" # 預設日期
            
        # 備註合成
        notes_parts = []
        if dept or user: notes_parts.append(f"人員: {dept}/{user}")
        if old_id: notes_parts.append(f"舊機: {old_id}")
        
        # 其他欄位 (第 6, 7 欄)
        for i in range(5, len(row)):
            val = row.iloc[i]
            if pd.notna(val) and str(val).lower() != "nan":
                notes_parts.append(str(val))
        
        notes = " | ".join(notes_parts)
        
        # 寫入資料庫
        cursor.execute("""
            INSERT INTO records (record_type, record_date, asset_id, notes, photo_paths, file_paths)
            VALUES (?, ?, ?, ?, ?, ?)
        """, ("換機", r_date, new_id, notes, "", ""))
        count += 1

    conn.commit()
    conn.close()
    print(f"匯入完成！成功新增 {count} 筆換機紀錄。")

if __name__ == "__main__":
    import_exchange()
