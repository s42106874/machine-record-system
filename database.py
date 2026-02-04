"""
資料庫模組 - 機台紀錄系統
處理 SQLite 資料庫的連線與操作
"""
import sqlite3
from datetime import datetime
from pathlib import Path

# 資料庫路徑 (位於 data 子目錄)
# --- 專業路徑定位 (支援單一執行檔模式與網路磁碟) ---
import sys
if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys.executable).parent
else:
    BASE_DIR = Path(__file__).parent

DB_PATH = BASE_DIR / "data" / "records.db"
# ---------------------------------------------------


def get_connection():
    """取得資料庫連線 (針對雲端環境增加 timeout)"""
    conn = sqlite3.connect(str(DB_PATH), timeout=20)
    conn.row_factory = sqlite3.Row  
    return conn


def init_db():
    """初始化資料庫，建立資料表"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            record_type TEXT NOT NULL CHECK(record_type IN ('交機', '換機', '報廢')),
            record_date DATE NOT NULL,
            asset_id TEXT,
            notes TEXT,
            photo_paths TEXT,
            file_paths TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # 優化：建立索引以加速查詢
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_record_type ON records(record_type)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_record_date ON records(record_date)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_asset_id ON records(asset_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_created_at ON records(created_at)")
    
    # 嘗試添加 file_paths 欄位 (如果舊資料庫沒有)
    try:
        cursor.execute("ALTER TABLE records ADD COLUMN file_paths TEXT")
    except:
        pass  # 欄位已存在
    
    conn.commit()
    conn.close()


def add_record(record_type: str, record_date: str, asset_id: str = None, 
               notes: str = None, photo_paths: list = None, file_paths: list = None) -> int:
    """
    新增一筆紀錄
    :param record_type: 紀錄類型 ('交機', '換機', '報廢')
    :param record_date: 紀錄日期 (YYYY-MM-DD)
    :param asset_id: 資產編號 (選填)
    :param notes: 備註 (選填)
    :param photo_paths: 照片路徑列表 (選填)
    :param file_paths: 文件檔案路徑列表 (選填)
    :return: 新增紀錄的 ID
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    # 將路徑列表轉為逗號分隔字串
    photos_str = ",".join(photo_paths) if photo_paths else ""
    files_str = ",".join(file_paths) if file_paths else ""
    
    cursor.execute("""
        INSERT INTO records (record_type, record_date, asset_id, notes, photo_paths, file_paths)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (record_type, record_date, asset_id, notes, photos_str, files_str))
    
    record_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    return record_id


def get_records(record_type: str = None, start_date: str = None, 
                end_date: str = None, search_text: str = None,
                limit: int = 50, offset: int = 0, sort_by: str = "date") -> list:
    """
    查詢紀錄
    :param sort_by: 排序方式 ("date" 或 "created")
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    query = "SELECT * FROM records WHERE 1=1"
    params = []
    
    if record_type:
        query += " AND record_type = ?"
        params.append(record_type)
    
    if start_date:
        query += " AND record_date >= ?"
        params.append(start_date)
    
    if end_date:
        query += " AND record_date <= ?"
        params.append(end_date)
    
    if search_text:
        query += " AND (asset_id LIKE ? OR notes LIKE ?)"
        params.extend([f"%{search_text}%", f"%{search_text}%"])
    
    if sort_by == "created":
        query += " ORDER BY created_at DESC"
    else:
        query += " ORDER BY record_date DESC, created_at DESC"
        
    query += f" LIMIT {limit} OFFSET {offset}"
    
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    
    # 轉換為字典列表
    result = []
    for row in rows:
        record = dict(row)
        # 將照片路徑字串轉回列表
        if record.get('photo_paths'):
            record['photo_paths'] = record['photo_paths'].split(',')
        else:
            record['photo_paths'] = []
        # 將文件路徑字串轉回列表
        if record.get('file_paths'):
            record['file_paths'] = record['file_paths'].split(',')
        else:
            record['file_paths'] = []
        result.append(record)
    
    return result


def get_records_count(record_type: str = None, start_date: str = None, 
                      end_date: str = None, search_text: str = None) -> int:
    """取得符合條件的紀錄總數"""
    conn = get_connection()
    cursor = conn.cursor()
    
    query = "SELECT COUNT(*) FROM records WHERE 1=1"
    params = []
    
    if record_type:
        query += " AND record_type = ?"
        params.append(record_type)
    
    if start_date:
        query += " AND record_date >= ?"
        params.append(start_date)
    
    if end_date:
        query += " AND record_date <= ?"
        params.append(end_date)
    
    if search_text:
        query += " AND (asset_id LIKE ? OR notes LIKE ?)"
        params.extend([f"%{search_text}%", f"%{search_text}%"])
    
    cursor.execute(query, params)
    count = cursor.fetchone()[0]
    conn.close()
    
    return count


def update_record(record_id: int, record_type: str, record_date: str, asset_id: str = None, 
                  notes: str = None, photo_paths: list = None, file_paths: list = None) -> bool:
    """更新紀錄"""
    conn = get_connection()
    cursor = conn.cursor()
    
    photos_str = ",".join(photo_paths) if photo_paths else ""
    files_str = ",".join(file_paths) if file_paths else ""
    
    cursor.execute("""
        UPDATE records 
        SET record_type=?, record_date=?, asset_id=?, notes=?, photo_paths=?, file_paths=?
        WHERE id=?
    """, (record_type, record_date, asset_id, notes, photos_str, files_str, record_id))
    
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0


def delete_record(record_id: int) -> bool:
    """刪除紀錄"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("DELETE FROM records WHERE id = ?", (record_id,))
    affected = cursor.rowcount
    conn.commit()
    conn.close()
    
    return affected > 0


# 初始化資料庫 (匯入時自動執行)
if __name__ == "__main__":
    init_db()
    print(f"資料庫已初始化: {DB_PATH}")
