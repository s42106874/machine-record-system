# Machine Management & Record System (機台紀錄系統)

一個基於 Python 和 CustomTkinter 開發的現代化桌面應用程式，專為 IT 資產管理設計，支持交機、換機與報廢紀錄的完整追蹤。

## 🌟 核心特色

- **現代化介面**：採用 Dark Mode 深色美學設計，提供流暢的視覺體驗。
- **多人雲端共享**：針對 OneDrive/網路分享硬碟 (Z 槽) 優化，支援多人同時讀取與資料即時同步。
- **高效能列表**：優化過的大量數據渲染邏輯，支援滑動載入且不抖動。
- **智慧路徑偵測**：無論是在本地開發環境還是在打包後的網路磁碟環境，皆能自動正確認位資料庫。
- **快速選取**：所有資產 ID 與備註內容皆可直接滑鼠選取複製，方便資訊傳遞。
- **自動備份**：內建資料庫自動備份機制，保留最近 7 天的歷史紀錄。

## 🛠️ 技術棧

- **GUI 框架**: CustomTkinter / Tkinter
- **資料庫**: SQLite3
- **打包工具**: PyInstaller
- **依賴庫**: Pillow, tkcalendar, pandas, openpyxl

## 📂 專案結構

- `app.py`: 系統主程式，包含所有 UI 邏輯與介面互動。
- `database.py`: 資料庫操作模組，負責紀錄的 CRUD 與連線管理。
- `build_tool.py`: 自動化打包指令碼，支援多種環境的路徑修復。
- `migration_tool.py`: 舊資料匯入工具 (支持 Excel 與資料夾批量匯入)。
- `data/`: 存放資料庫檔案 (`records.db`) 與所有上傳的媒體附件。

## 🚀 部署與使用

### 開發環境
1. 安裝 Python 3.10+
2. 安裝依賴：`pip install customtkinter tkcalendar pillow pandas openpyxl`
3. 執行：`python app.py`

### 雲端部署 (公司內部使用)
1. 執行 `python build_tool.py` 進行打包。
2. 將生成的 `dist/機台紀錄系統` 資料夾上傳至雲端硬碟或網路共享路徑。
3. 使用者直接執行目錄下的 `機台紀錄系統.exe` 即可。

## 📝 備註與隱私
此專案已移除所有敏感個人資訊與公司特定路徑設定，改為動態偵測機制。附件照片將自動依照 `類型/年-月` 進行分類儲存，方便維護。

---
Created by SGS TC IT | Powered by Antigravity AI
