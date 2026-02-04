"""
機台紀錄系統 - CustomTkinter 桌面版 v4 (效能優化版)
"""
import ctypes
import sys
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
        self.geometry("1100x700")
        self.minsize(900, 600)
        self.configure(fg_color=COLORS["bg_dark"])
        
        self.selected_photos = []
        self.selected_files = []
        self.current_offset = 0
        self.is_loading = False
        self.has_more = True
        self.load_id = 0 
        self.search_job = None 
        self.editing_id = None # 正在編輯的紀錄 ID
        
        # 啟動自動備份
        self._auto_backup()
        
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._create_ui()
        self.after(100, self.load_records)

    def _auto_backup(self):
        """自動備份資料庫 (保留最近 7 天)"""
        backup_dir = DATA_DIR / "backups"
        backup_dir.mkdir(exist_ok=True)
        
        # 備份檔案名
        today = datetime.now().strftime("%Y%m%d")
        dest = backup_dir / f"records_backup_{today}.db"
        
        if not dest.exists() and (DATA_DIR / "records.db").exists():
            shutil.copy2(DATA_DIR / "records.db", dest)
        
        # 清理 7 天前的備份
        backups = sorted(list(backup_dir.glob("*.db")))
        if len(backups) > 7:
            for b in backups[:-7]:
                try: os.remove(b)
                except: pass
    def _on_close(self):
        """關閉視窗確認"""
        if messagebox.askyesno("確認", "確定要關閉程式嗎？"):
            self.destroy()
    
    def _create_ui(self):
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.pack(fill="both", expand=True, padx=15, pady=15)
        
        # 左側 - 表單
        left = ctk.CTkFrame(main, fg_color=COLORS["bg_card"], corner_radius=15, width=340, 
                            border_width=2, border_color=COLORS["bg_card"])
        left.pack(side="left", fill="y", padx=(0, 15))
        left.pack_propagate(False)
        self.left_panel = left
        
        self._create_form(left)
        
        # 右側 - 列表
        right = ctk.CTkFrame(main, fg_color=COLORS["bg_card"], corner_radius=15)
        right.pack(side="right", fill="both", expand=True)
        
        self._create_list(right)
    
    def _create_form(self, parent):
        """表單區 (固定底部按鈕 version)"""
        # --- 底部按鈕區 (固定在最下面) ---
        footer = ctk.CTkFrame(parent, fg_color="transparent")
        footer.pack(side="bottom", fill="x", padx=15, pady=10)
        
        self.save_btn = ctk.CTkButton(footer, text="✓ 儲存紀錄", height=45, font=ctk.CTkFont(size=15, weight="bold"),
                                      fg_color=COLORS["primary"], command=self.save_record)
        self.save_btn.pack(fill="x", pady=(0, 5))
        
        self.cancel_edit_btn = ctk.CTkButton(footer, text="✕ 取消編輯", height=35, fg_color="#475569", 
                                             command=self._cancel_edit)
        # 預設不顯示
        
        # --- 上方可捲動內容區 ---
        self.form_body = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        self.form_body.pack(side="top", fill="both", expand=True, padx=5, pady=5)
        
        # 標題
        self.form_title = ctk.CTkLabel(self.form_body, text="📋 新增紀錄", font=ctk.CTkFont(size=20, weight="bold"))
        self.form_title.pack(pady=(10, 10))
        
        # 類型
        type_frame = ctk.CTkFrame(self.form_body, fg_color="transparent")
        type_frame.pack(fill="x", padx=10, pady=5)
        
        self.record_type_var = ctk.StringVar(value="交機")
        for text, value, color in [("▶ 交機", "交機", COLORS["delivery"]), 
                                    ("◆ 換機", "換機", COLORS["exchange"]), 
                                    ("✖ 報廢", "報廢", COLORS["scrap"])]:
            ctk.CTkRadioButton(type_frame, text=text, variable=self.record_type_var, 
                               value=value, fg_color=color, hover_color=color,
                               command=self._on_type_change,
                               font=ctk.CTkFont(size=14, weight="bold"), width=85).pack(side="left", padx=2)
        
        # 日期
        ctk.CTkLabel(self.form_body, text="日期", font=ctk.CTkFont(size=12)).pack(anchor="w", padx=10, pady=(10, 2))
        date_container = ctk.CTkFrame(self.form_body, fg_color="#374151", corner_radius=6)
        date_container.pack(fill="x", padx=10)
        self.date_entry = DateEntry(date_container, width=18, background='#6366f1', foreground='white',
                                     borderwidth=0, font=('Microsoft JhengHei', 11), date_pattern='yyyy-mm-dd')
        self.date_entry.pack(fill="x", padx=8, pady=8)
        
        # 動態欄位容器
        self.dynamic_frame = ctk.CTkFrame(self.form_body, fg_color="transparent")
        self.dynamic_frame.pack(fill="x", pady=0)
        
        # --- 通用 / 新機 ID ---
        self.asset_label = ctk.CTkLabel(self.dynamic_frame, text="資產編號", font=ctk.CTkFont(size=12))
        self.asset_label.pack(anchor="w", padx=10, pady=(10, 2))
        self.asset_entry = ctk.CTkEntry(self.dynamic_frame, placeholder_text="P3001234", height=35)
        self.asset_entry.pack(fill="x", padx=10)
        
        # --- 換機專用：部門 ---
        self.dept_label = ctk.CTkLabel(self.dynamic_frame, text="部門", font=ctk.CTkFont(size=12))
        self.dept_entry = ctk.CTkEntry(self.dynamic_frame, placeholder_text="例如: NDT", height=35)
        
        # --- 換機專用：帳號 ---
        self.account_label = ctk.CTkLabel(self.dynamic_frame, text="帳號", font=ctk.CTkFont(size=12))
        self.account_entry = ctk.CTkEntry(self.dynamic_frame, placeholder_text="例如: daniel.cheng", height=35)
        
        # --- 換機專用：舊機 ID ---
        self.old_asset_label = ctk.CTkLabel(self.dynamic_frame, text="舊機 ID", font=ctk.CTkFont(size=12))
        self.old_asset_entry = ctk.CTkEntry(self.dynamic_frame, placeholder_text="舊機編號", height=35)
        
        # --- 換機發信 (勾選框) ---
        self.mail_sent_var = tk.BooleanVar(value=False)
        self.mail_sent_cb = ctk.CTkCheckBox(self.dynamic_frame, text="交機發信 (√/X)", variable=self.mail_sent_var, 
                                            font=ctk.CTkFont(size=12), checkbox_width=20, checkbox_height=20)
        
        # 備註
        ctk.CTkLabel(self.form_body, text="備註", font=ctk.CTkFont(size=12)).pack(anchor="w", padx=10, pady=(10, 2))
        self.notes_text = ctk.CTkTextbox(self.form_body, height=60, font=ctk.CTkFont(size=12))
        self.notes_text.pack(fill="x", padx=10)
        
        # 上傳按鈕
        btn_frame = ctk.CTkFrame(self.form_body, fg_color="transparent")
        btn_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkButton(btn_frame, text="📷 照片", width=90, height=32, fg_color="#374151",
                      command=self.select_photos).pack(side="left", padx=(0, 5))
        ctk.CTkButton(btn_frame, text="📎 附件", width=90, height=32, fg_color="#374151",
                      command=self.select_files).pack(side="left")
        
        self.file_list_scroll = ctk.CTkScrollableFrame(self.form_body, height=80, fg_color="#1e293b", corner_radius=8)
        self.file_list_scroll.pack(fill="x", padx=10, pady=5)
        
        self.upload_label = ctk.CTkLabel(self.form_body, text="", font=ctk.CTkFont(size=11), text_color=COLORS["text_secondary"])
        self.upload_label.pack(anchor="w", padx=10, pady=(0, 10))
        
        # 初始化動態欄位顯示
        self._on_type_change()

    def _on_type_change(self):
        """當切換紀錄類型時，動態調整欄位"""
        r_type = self.record_type_var.get()
        
        # 先隱藏所有動態欄位
        self.asset_label.pack_forget()
        self.asset_entry.pack_forget()
        self.dept_label.pack_forget()
        self.dept_entry.pack_forget()
        self.account_label.pack_forget()
        self.account_entry.pack_forget()
        self.old_asset_label.pack_forget()
        self.old_asset_entry.pack_forget()
        self.mail_sent_cb.pack_forget()
        
        if r_type == "換機":
            self.asset_label.configure(text="新機 ID (領用)")
            # 依序排列: 舊機 -> 新機 -> 部門 -> 帳號 -> 發信
            self.old_asset_label.pack(anchor="w", padx=10, pady=(10, 2))
            self.old_asset_entry.pack(fill="x", padx=10)
            
            self.asset_label.pack(anchor="w", padx=10, pady=(10, 2))
            self.asset_entry.pack(fill="x", padx=10)
            
            self.dept_label.pack(anchor="w", padx=10, pady=(10, 2))
            self.dept_entry.pack(fill="x", padx=10)
            self.account_label.configure(text="帳號 (名稱)")
            self.account_label.pack(anchor="w", padx=10, pady=(10, 2))
            self.account_entry.pack(fill="x", padx=10)
            
            self.mail_sent_cb.pack(anchor="w", padx=10, pady=(15, 5))
        else:
            self.asset_label.configure(text="資產編號")
            self.asset_label.pack(anchor="w", padx=10, pady=(10, 2))
            self.asset_entry.pack(fill="x", padx=10)
    
    def _create_list(self, parent):
        """列表區"""
        # 搜尋列
        search_frame = ctk.CTkFrame(parent, fg_color="transparent")
        search_frame.pack(fill="x", padx=15, pady=10)
        
        self.filter_type_var = ctk.StringVar(value="全部")
        ctk.CTkOptionMenu(search_frame, variable=self.filter_type_var, width=80, height=32,
                          values=["全部", "交機", "換機", "報廢"],
                          command=lambda _: self.load_records()).pack(side="left", padx=(0, 8))
        
        self.search_entry = ctk.CTkEntry(search_frame, placeholder_text="搜尋...", height=32, width=150)
        self.search_entry.pack(side="left", padx=(0, 8))
        self.search_entry.bind("<KeyRelease>", self._on_search_key)
        
        ctk.CTkLabel(search_frame, text="從", font=ctk.CTkFont(size=11)).pack(side="left", padx=(10, 3))
        start_container = ctk.CTkFrame(search_frame, fg_color="#374151", corner_radius=4)
        start_container.pack(side="left", padx=(0, 5))
        self.start_date_entry = DateEntry(start_container, width=10, 
                                           background='#3b82f6', foreground='white',
                                           headersbackground='#1e3a5f', headersforeground='white',
                                           selectbackground='#6366f1', selectforeground='white',
                                           normalbackground='#1e293b', normalforeground='white',
                                           weekendbackground='#334155', weekendforeground='#f59e0b',
                                           borderwidth=0, font=('Microsoft JhengHei', 9), date_pattern='yyyy-mm-dd')
        self.start_date_entry.pack(padx=4, pady=4)
        self.start_date_entry.delete(0, "end")
        
        ctk.CTkLabel(search_frame, text="到", font=ctk.CTkFont(size=11)).pack(side="left", padx=(0, 3))
        end_container = ctk.CTkFrame(search_frame, fg_color="#374151", corner_radius=4)
        end_container.pack(side="left", padx=(0, 5))
        self.end_date_entry = DateEntry(end_container, width=10, 
                                         background='#3b82f6', foreground='white',
                                         headersbackground='#1e3a5f', headersforeground='white',
                                         selectbackground='#6366f1', selectforeground='white',
                                         normalbackground='#1e293b', normalforeground='white',
                                         weekendbackground='#334155', weekendforeground='#f59e0b',
                                         borderwidth=0, font=('Microsoft JhengHei', 9), date_pattern='yyyy-mm-dd')
        self.end_date_entry.pack(padx=4, pady=4)
        self.end_date_entry.delete(0, "end")
        
        ctk.CTkButton(search_frame, text="✕", width=30, height=32, fg_color="#374151",
                      hover_color="#ef4444", command=self._clear_dates).pack(side="left", padx=(0, 5))
        
        search_btn = ctk.CTkButton(search_frame, text="🔍", width=40, height=32, command=self.load_records)
        search_btn.pack(side="left", padx=(0, 8))

        # 排序選擇
        self.sort_var = ctk.StringVar(value="按日期")
        self.sort_menu = ctk.CTkOptionMenu(
            search_frame, 
            variable=self.sort_var, 
            width=100, 
            height=32,
            values=["按日期", "最新建立"],
            command=lambda _: self.load_records()
        )
        self.sort_menu.pack(side="left")
        
        # 列表標題與統計
        self.stats_label = ctk.CTkLabel(parent, text="載入中...", font=ctk.CTkFont(size=12), text_color=COLORS["text_secondary"])
        self.stats_label.pack(anchor="w", padx=20, pady=(0, 5))

        # 列表
        self.records_scroll = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        self.records_scroll.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        
        # 綁定滾動偵測 - 綁定到多個組件確保觸發
        self._bind_events_recursive(self.records_scroll, self._on_scroll)
        self._bind_events_recursive(self.records_scroll._parent_canvas, self._on_scroll)
    
    def _clear_dates(self):
        """清空日期篩選"""
        self.start_date_entry.delete(0, "end")
        self.end_date_entry.delete(0, "end")
        self.load_records()

    def _on_search_key(self, event):
        """搜尋防抖：停等 300ms 才執行查詢"""
        if self.search_job:
            self.after_cancel(self.search_job)
        self.search_job = self.after(300, self.load_records)

    def _on_scroll(self, event):
        """偵測滾動到底部"""
        if self.is_loading or not self.has_more:
            return
        
        # 強制更新 UI 資料以取得最新滾動座標
        self.update_idletasks()
        
        canvas = self.records_scroll._parent_canvas
        y_max = canvas.yview()[1]
        
        # 當滑動超過 80% (再放寬一點點) 就載入下一波
        if y_max >= 0.80:
            self._load_more()

    def _bind_events_recursive(self, widget, on_scroll, on_enter=None, on_leave=None):
        """遞迴綁定所有事件，確保滑鼠在子元件上也能正確觸發父元件功能"""
        widget.bind("<MouseWheel>", on_scroll, add="+")
        widget.bind("<Button-4>", on_scroll, add="+")
        widget.bind("<Button-5>", on_scroll, add="+")
        
        if on_enter: widget.bind("<Enter>", on_enter, add="+")
        if on_leave: widget.bind("<Leave>", on_leave, add="+")
        
        for child in widget.winfo_children():
            self._bind_events_recursive(child, on_scroll, on_enter, on_leave)

    def _load_more(self):
        """載入下一頁"""
        if self.is_loading:
            return
        self.is_loading = True
        self.load_records(append=True)
        self.is_loading = False
    
    def select_photos(self):
        files = filedialog.askopenfilenames(title="選擇照片", 
                    filetypes=[("圖片", "*.jpg *.jpeg *.png *.gif *.webp *.jfif")])
        self.selected_photos.extend(files)
        self._update_upload_label()
    
    def select_files(self):
        files = filedialog.askopenfilenames(title="選擇附件",
                    filetypes=[("所有檔案", "*.*"), ("Outlook", "*.msg"), ("PDF", "*.pdf")])
        self.selected_files.extend(files)
        self._update_upload_label()
    
    def _update_upload_label(self):
        """刷新上傳檔案列表 (帶刪除按鈕)"""
        # 清空舊列表
        for w in self.file_list_scroll.winfo_children():
            w.destroy()
            
        combined = []
        for p in self.selected_photos: combined.append(('photo', p))
        for f in self.selected_files: combined.append(('file', f))
        
        if not combined:
            ctk.CTkLabel(self.file_list_scroll, text="📁 尚無附件", font=ctk.CTkFont(size=11), 
                         text_color="#64748b").pack(pady=20)
            self.upload_label.configure(text="")
            return

        for ftype, path_str in combined:
            row = ctk.CTkFrame(self.file_list_scroll, fg_color="#334155", height=28)
            row.pack(fill="x", pady=2, padx=2)
            
            icon = "📷" if ftype == 'photo' else "📎"
            # 如果是完整路徑則顯示檔名，否則直接顯示名稱
            name = Path(path_str).name
            display_name = name[:20] + ".." if len(name) > 20 else name
            
            ctk.CTkLabel(row, text=f"{icon} {display_name}", font=ctk.CTkFont(size=11)).pack(side="left", padx=8)
            
            # 刪除按鈕 (紅色懸停，並加強寬度)
            btn = ctk.CTkButton(row, text="✕", width=25, height=22, fg_color="transparent", 
                                text_color="#94a3b8", hover_color="#ef4444", 
                                command=lambda p=path_str, t=ftype: self._remove_selected_file(p, t))
            btn.pack(side="right", padx=2)

        self.upload_label.configure(text=f"計: {len(self.selected_photos)} 圖, {len(self.selected_files)} 檔")

    def _remove_selected_file(self, path_str, ftype):
        """從佇列中移除單一檔案"""
        if ftype == 'photo':
            if path_str in self.selected_photos: self.selected_photos.remove(path_str)
        else:
            if path_str in self.selected_files: self.selected_files.remove(path_str)
        self._update_upload_label()
    
    def save_record(self):
        record_type = self.record_type_var.get()
        record_date = self.date_entry.get().strip() or datetime.now().strftime("%Y-%m-%d")
        asset_id = self.asset_entry.get().strip()
        user_notes = self.notes_text.get("1.0", "end-1c").strip()
        
        # 換機專用處理
        if record_type == "換機":
            old_id = self.old_asset_entry.get().strip() or "nan"
            dept = self.dept_entry.get().strip() or "nan"
            acc = self.account_entry.get().strip() or "nan"
            mail_sent = "√" if self.mail_sent_var.get() else "X"
            
            # 格式化換行顯示: 舊機 -> 新機 -> 部門 -> 帳號 -> 交機發信 -> 備註
            notes = f"舊機: {old_id}\n部門: {dept}\n帳號: {acc}\n交機發信: {mail_sent}"
            if user_notes:
                notes += f"\n備註: {user_notes}"
        else:
            notes = user_notes
        
        # 複製檔案 (如果是編輯，可能不選擇新檔案)
        # 注意：目前實作會疊加新選擇的檔案到原有的紀錄中 (如果 database.update 處理的話)
        # 這裡為了簡單，目前先處理存檔邏輯
        
        new_photo_paths = []
        for photo in self.selected_photos:
            if Path(photo).exists() and not str(photo).startswith(str(STORAGE_DIR)):
                ext = Path(photo).suffix.lower()
                orig_name = Path(photo).stem
                new_name = f"{datetime.now().strftime('%Y%m%d_%H%M')}_{orig_name}{ext}"
                target = get_storage_path(record_type, record_date, new_name)
                shutil.copy2(photo, target)
                new_photo_paths.append(new_name)
            else:
                new_photo_paths.append(Path(photo).name)
        
        new_file_paths = []
        for f in self.selected_files:
            if Path(f).exists() and not str(f).startswith(str(STORAGE_DIR)):
                ext = Path(f).suffix.lower()
                orig_name = Path(f).stem
                new_name = f"{datetime.now().strftime('%Y%m%d_%H%M')}_{orig_name}{ext}"
                target = get_storage_path(record_type, record_date, new_name)
                shutil.copy2(f, target)
                new_file_paths.append(new_name)
            else:
                new_file_paths.append(Path(f).name)
        
        if self.editing_id:
            update_record(
                self.editing_id,
                record_type=record_type,
                record_date=record_date,
                asset_id=asset_id or None,
                notes=notes or None,
                photo_paths=new_photo_paths,
                file_paths=new_file_paths
            )
            messagebox.showinfo("成功", "紀錄已更新")
            self._cancel_edit()
        else:
            record_id = add_record(
                record_type=record_type,
                record_date=record_date,
                asset_id=asset_id or None,
                notes=notes or None,
                photo_paths=new_photo_paths,
                file_paths=new_file_paths
            )
            messagebox.showinfo("成功", f"已儲存 (ID: {record_id})")
            self._clear_form()
        
        self.load_records()

    def _clear_form(self):
        """清空表單"""
        self.date_entry.delete(0, "end")
        self.date_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.asset_entry.delete(0, "end")
        self.dept_entry.delete(0, "end")
        self.account_entry.delete(0, "end")
        self.old_asset_entry.delete(0, "end")
        self.notes_text.delete("1.0", "end")
        self.selected_photos.clear()
        self.selected_files.clear()
        self._update_upload_label()

    def _cancel_edit(self):
        """取消編輯模式"""
        self.editing_id = None
        self.left_panel.configure(border_color=COLORS["bg_card"]) # 還原邊框顏色
        self.form_title.configure(text="📋 新增紀錄", text_color="white")
        self.save_btn.configure(text="✓ 儲存紀錄")
        self.cancel_edit_btn.pack_forget()
        self._clear_form()
        self._on_type_change()
        self._show_toast("已取消編輯")
    
    def load_records(self, append=False):
        """載入紀錄 (優化效能版)"""
        self.load_id += 1
        
        if not append:
            # 批次清理優化：先隱藏捲動區域再清理，避免清空過程中的佈局震盪
            for w in self.records_scroll.winfo_children():
                w.destroy()
            self.current_offset = 0
            self.has_more = True
            self.records_scroll._parent_canvas.yview_moveto(0)
        
        r_type = self.filter_type_var.get()
        s_date = self.start_date_entry.get().strip() or None
        e_date = self.end_date_entry.get().strip() or None
        search_text = self.search_entry.get().strip() or None
        
        limit = 30
        offset = self.current_offset if append else 0
        sort_by = "created" if self.sort_var.get() == "最新建立" else "date"
        
        records = get_records(
            record_type=None if r_type == "全部" else r_type,
            start_date=s_date,
            end_date=e_date,
            search_text=search_text,
            limit=limit,
            offset=offset,
            sort_by=sort_by
        )
        
        if not append:
            total_db_count = get_records_count(
                record_type=None if r_type == "全部" else r_type,
                start_date=s_date,
                end_date=e_date,
                search_text=search_text
            )
            self.stats_label.configure(text=f"📊 共 {total_db_count} 筆紀錄 (按 {self.sort_var.get()} 排序)")
            
        if not records and self.current_offset == 0:
            ctk.CTkLabel(self.records_scroll, text="📭 尚無紀錄", 
                         font=ctk.CTkFont(size=14), text_color=COLORS["text_secondary"]).pack(pady=40)
            self.has_more = False
            return

        # 核心優化：渲染這批次的紀錄 (不呼叫 update_idletasks 直到全部完成)
        for record in records:
            self._create_card(record)
        
        self.current_offset += len(records)
        self.has_more = (len(records) == limit)
        
        if not self.has_more and self.current_offset > 0:
            ctk.CTkLabel(self.records_scroll, text="✨ 已顯示所有紀錄", 
                         font=ctk.CTkFont(size=12), text_color=COLORS["text_secondary"]).pack(pady=20)
        
        # 全部添加完後才進行一次性的 UI 刷新
        self.after(10, self.update_idletasks)
    def _create_card(self, record):
        """卡片 - 頂級視覺優化版本 (Glassmorphism & Better Hierarchy)"""
        colors = {"交機": COLORS["delivery"], "換機": COLORS["exchange"], "報廢": COLORS["scrap"]}
        icons = {"交機": "📦", "換機": "🔄", "報廢": "🗑️"} # 換更直觀的圖示
        color = colors.get(record["record_type"], COLORS["primary"])
        icon = icons.get(record["record_type"], "📋")
        
        # 外框卡片
        card = ctk.CTkFrame(self.records_scroll, fg_color="#1e293b", corner_radius=12, border_width=1, border_color="#334155")
        card.pack(fill="x", pady=6, padx=8)

        def _on_enter(e): 
            card.configure(border_color=color)
            for child in [content, id_row, ent_id, txt_notes if record.get('notes') else None, file_frame if all_files else None, btn_container]:
                if child: 
                    try: child.configure(bg="#24334a")
                    except: pass
                    if hasattr(child, 'configure') and 'readonlybackground' in child.keys():
                        child.configure(readonlybackground="#24334a")

        def _on_leave(e):
            x, y = card.winfo_pointerxy()
            containing = card.winfo_containing(x, y)
            if not containing or not str(containing).startswith(str(card)):
                card.configure(border_color="#334155")
                for child in [content, id_row, ent_id, txt_notes if record.get('notes') else None, file_frame if all_files else None, btn_container]:
                    if child: 
                        try: child.configure(bg="#1e293b")
                        except: pass
                        if hasattr(child, 'configure') and 'readonlybackground' in child.keys():
                            child.configure(readonlybackground="#1e293b")
        
        # 左側色帶 (漸層感覺)
        accent_bar = tk.Frame(card, bg=color, width=4)
        accent_bar.pack(side="left", fill="y")
        
        # 內容容器 (使用標準 tk.Frame 以極速渲染)
        content = tk.Frame(card, bg="#1e293b") 
        content.pack(side="left", fill="both", expand=True, padx=(15, 40), pady=12)
        
        # --- 第一行: 類型與日期 ---
        top_row = tk.Frame(content, bg="#1e293b")
        top_row.pack(fill="x")
        
        badge_frame = ctk.CTkFrame(top_row, fg_color="#2d3748", corner_radius=6, height=24) 
        badge_frame.pack(side="left")
        badge_frame.pack_propagate(False)
        
        ctk.CTkLabel(badge_frame, text=f" {icon} {record['record_type']} ", 
                     font=ctk.CTkFont(size=12, weight="bold"), text_color=color).pack(padx=6)
        
        ctk.CTkLabel(top_row, text=record["record_date"], font=ctk.CTkFont(size=11),
                     text_color=COLORS["text_secondary"]).pack(side="right", padx=(5, 10))
        
        # --- 第二行: 資產 ID ---
        id_row = tk.Frame(content, bg="#1e293b")
        id_row.pack(fill="x", pady=(8, 0))
        
        new_id = record.get('asset_id') or "N/A"
        if record['record_type'] == "換機":
            import re
            old_match = re.search(r"舊機: (.*?)(?:\n|\||$)", record.get('notes', ""))
            old_id = old_match.group(1).strip() if old_match else "N/A"
            display_id = f"{old_id}  ➔  {new_id}"
        else:
            display_id = new_id
            
        # 使用標準 tk.Entry (極輕量且可選取)
        ent_id = tk.Entry(id_row, font=("Microsoft JhengHei", 11, "bold"),
                          fg="white", bg="#1e293b", borderwidth=0, 
                          readonlybackground="#1e293b", insertbackground="white")
        ent_id.insert(0, display_id)
        ent_id.configure(state="readonly")
        ent_id.pack(side="left", fill="x", expand=True)
        
        # --- 第三行: 備註 ---
        if record.get('notes'):
            notes_val = record['notes'].replace(" | ", "\n") 
            line_count = notes_val.count('\n') + 1
            h = min(max(line_count, 1), 6) # 計算行數
            
            # 使用標準 tk.Text (渲染速度快 10 倍)
            txt_notes = tk.Text(content, font=("Microsoft JhengHei", 10),
                               fg="#cbd5e1", bg="#1e293b", borderwidth=0,
                               padx=0, pady=0, height=h, wrap="word")
            txt_notes.insert("1.0", notes_val)
            txt_notes.configure(state="disabled")
            txt_notes.pack(fill="x", pady=(4, 0))

        # --- 第四行: 附件清單 ---
        all_files = []
        for name in record.get('photo_paths', []):
            path = find_file(name, record['record_type'], record['record_date'])
            if path: all_files.append(('photo', name, path))
        for name in record.get('file_paths', []):
            path = find_file(name, record['record_type'], record['record_date'])
            if path: all_files.append(('file', name, path))
        
        if all_files:
            file_frame = tk.Frame(content, bg="#1e293b")
            file_frame.pack(anchor="w", pady=(10, 0))
            
            for ftype, name, path in all_files[:8]:
                ext = path.suffix.lower()
                icon_sym = "🖼️" if ext in IMAGE_EXTS else "📄"
                # 簡化顯示檔名
                display = name if len(name) < 12 else name[:10] + ".."
                
                cmd = (lambda p=path: self._preview_image(p)) if ext in IMAGE_EXTS else (lambda p=path: os.startfile(str(p)))
                
                btn = ctk.CTkButton(file_frame, text=f"{icon_sym} {display}",
                                    font=ctk.CTkFont(size=10), fg_color="#334155",
                                    hover_color=color, height=24, width=80, corner_radius=6, command=cmd)
                btn.pack(side="left", padx=2)
        
        # 懸浮的操作按鈕 (右下角)
        btn_container = tk.Frame(card, bg="#1e293b")
        btn_container.place(relx=1.0, rely=1.0, x=-8, y=-8, anchor="se")
        
        for icon_text, cmd, h_color in [("✎", lambda: self._edit_record(record), COLORS["primary"]),
                                          ("×", lambda: self._delete_record(record), "#ef4444")]:
            btn = ctk.CTkButton(btn_container, text=icon_text, width=28, height=28, fg_color="#334155",
                                hover_color=h_color, text_color="#f1f5f9", font=ctk.CTkFont(size=16),
                                corner_radius=6, command=cmd)
            btn.pack(side="left", padx=2)
        
        # 僅綁定卡片本身與大區塊，避免過度遞迴
        card.bind("<Enter>", _on_enter)
        card.bind("<Leave>", _on_leave)
        # 手動將滾輪事件傳遞到捲動容器 (自定義組件通常已處理，但確保穩定性)
        card.bind("<MouseWheel>", lambda e: self.records_scroll._parent_canvas.yview_scroll(int(-1*(e.delta/120)), "units"))

    
    def _preview_image(self, path):
        """圖片預覽"""
        popup = ctk.CTkToplevel(self)
        popup.title(path.name)
        popup.geometry("700x500")
        popup.configure(fg_color=COLORS["bg_dark"])
        popup.attributes("-topmost", True)
        
        try:
            img = Image.open(path)
            ratio = min(680 / img.width, 450 / img.height, 1.0)
            size = (int(img.width * ratio), int(img.height * ratio))
            img = img.resize(size, Image.Resampling.LANCZOS)
            photo = ctk.CTkImage(light_image=img, dark_image=img, size=size)
            
            label = ctk.CTkLabel(popup, image=photo, text="")
            label.pack(expand=True)
            label.image = photo
            
            ctk.CTkButton(popup, text="用預設程式開啟", fg_color="#334155",
                          command=lambda: os.startfile(str(path.absolute()))).pack(pady=10)
        except:
            ctk.CTkLabel(popup, text="無法載入").pack(expand=True)
    
    def _copy_to_clipboard(self, text, label="內容"):
        """複製到剪貼簿並顯示提示"""
        self.clipboard_clear()
        self.clipboard_append(text)
        self._show_toast(f"✅ 已複製{label}")

    def _show_toast(self, message):
        """顯示彈出式自動消失提示"""
        toast = ctk.CTkLabel(self, text=message, font=ctk.CTkFont(size=13, weight="bold"),
                             fg_color=COLORS["primary"], text_color="white",
                             corner_radius=8, width=150, height=35)
        toast.place(relx=0.5, rely=0.9, anchor="center")
        self.after(1500, toast.destroy)

    def _show_context_menu(self, event, record):
        """右鍵選單"""
        menu = tk.Menu(self, tearoff=0, bg="#1e293b", fg="white", activebackground=COLORS["primary"], font=("Microsoft JhengHei", 10))
        
        if record.get("asset_id"):
            menu.add_command(label=f"📋 複製 ID ({record['asset_id']})", 
                             command=lambda: self._copy_to_clipboard(record["asset_id"], "ID"))
            
        if record.get("notes"):
            menu.add_command(label="📝 複製備註內容", 
                             command=lambda: self._copy_to_clipboard(record["notes"], "備註"))
        
        full_info = f"【{record['record_type']}】\n日期: {record['record_date']}\nID: {record.get('asset_id','')}\n備註: {record.get('notes','')}"
        menu.add_separator()
        
        menu.add_command(label="✎ 編輯此紀錄", 
                         command=lambda: self._edit_record(record))
        menu.add_command(label="🗑️ 刪除此紀錄", 
                         command=lambda: self._delete_record(record))
        menu.add_separator()
        
        menu.add_command(label="📄 複製整筆資訊", 
                         command=lambda: self._copy_to_clipboard(full_info, "整筆資訊"))
        
        menu.post(event.x_root, event.y_root)

    def _edit_record(self, record):
        """進入編輯模式，填充表單"""
        self.editing_id = record["id"]
        
        # 切換 UI 狀態
        self.save_btn.configure(text="💾 更新紀錄")
        self.cancel_edit_btn.pack(fill="x", padx=15, pady=(0, 15), side="bottom")
        
        # 填充基本資料
        self.record_type_var.set(record["record_type"])
        self._on_type_change() # 觸發 UI 欄位切換
        
        # 修正日期填充 (使用 set_date 比 insert 穩定)
        try:
            self.date_entry.set_date(datetime.strptime(record["record_date"], "%Y-%m-%d"))
        except:
            pass
        
        self.asset_entry.delete(0, "end")
        # 確保移除可能殘留的箭頭、X、√ 等符號
        clean_id = (record["asset_id"] or "").lstrip("→X√ ").strip()
        self.asset_entry.insert(0, clean_id)
        
        # 如果是換機，解析備註中的欄位 (增加容錯率)
        if record["record_type"] == "換機":
            import re
            notes = record.get("notes", "")
            
            # 使用更彈性的 Regex
            old_id = re.search(r"舊機[:：]\s*(.*?)(?:\n|$)", notes)
            dept = re.search(r"部門[:：]\s*(.*?)(?:\n|$)", notes)
            acc = re.search(r"帳號[:：]\s*(.*?)(?:\n|$)", notes)
            mail_sent = re.search(r"交機發信[:：]\s*(.*?)(?:\n|$)", notes)
            real_notes = re.search(r"備註[:：]\s*(.*)", notes, re.S)
            
            # 如果解析出來都是空，就把原內容塞進備註，避免資料消失
            if not any([old_id, dept, acc]):
                self.notes_text.delete("1.0", "end")
                self.notes_text.insert("1.0", notes)
            else:
                self.old_asset_entry.delete(0, "end")
                self.old_asset_entry.insert(0, old_id.group(1).strip() if old_id else "")
                
                self.dept_entry.delete(0, "end")
                self.dept_entry.insert(0, dept.group(1).strip() if dept else "")
                
                self.account_entry.delete(0, "end")
                self.account_entry.insert(0, acc.group(1).strip() if acc else "")
                
                # 勾選框狀態
                if mail_sent and "√" in mail_sent.group(1):
                    self.mail_sent_var.set(True)
                else:
                    self.mail_sent_var.set(False)
                
                self.notes_text.delete("1.0", "end")
                self.notes_text.insert("1.0", real_notes.group(1).strip() if real_notes else "")
        else:
            self.notes_text.delete("1.0", "end")
            self.notes_text.insert("1.0", record.get("notes", "") or "")
            
        # 預覽已有檔案
        self.selected_photos = list(record.get("photo_paths", []))
        self.selected_files = list(record.get("file_paths", []))
        self._update_upload_label()
        
        # 視覺提醒：左側面板變色 (藍色邊框) + 標題變換
        self.left_panel.configure(border_color=COLORS["primary"])
        self.form_title.configure(text="📝 編輯模式", text_color=COLORS["primary"])
        
        self._show_toast("已進入編輯模式")

    def _delete_record(self, record):
        if messagebox.askyesno("確認", f"刪除此紀錄？\n{record.get('asset_id', '')}"):
            delete_record(record["id"])
            self.load_records()


if __name__ == "__main__":
    app = App()
    app.mainloop()
