import sqlite3
from pathlib import Path

db_path = Path("data/records.db")
if not db_path.exists():
    print("Database not found!")
    exit()

conn = sqlite3.connect(str(db_path))
cursor = conn.cursor()

# 找出所有資產編號開頭有特殊符號或空格的紀錄
# 包括 箭頭 →, 勾選 √, 叉叉 X 以及空格
cursor.execute("SELECT id, asset_id FROM records")
rows = cursor.fetchall()

count = 0
for row_id, asset_id in rows:
    if not asset_id: continue
    
    # 移除開頭的特殊符號和空格
    # 注意：這裡 lstrip 會移除字串開頭出現在括號內的所有字元
    new_id = asset_id.lstrip("→X√ ").strip()
    
    if new_id != asset_id:
        cursor.execute("UPDATE records SET asset_id = ? WHERE id = ?", (new_id, row_id))
        count += 1

conn.commit()
conn.close()
print(f"成功清理 {count} 筆紀錄 (已移除開頭的 →, X, √ 或空格)！")
