"""发送历史和持久化."""

import json
import os
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

HISTORY_DIR = os.path.join(str(Path.home()), ".config", "kindle-send")
HISTORY_FILE = os.path.join(HISTORY_DIR, "history.json")
CONFIG_FILE = os.path.join(HISTORY_DIR, "client.json")
SETTINGS_FILE = os.path.join(HISTORY_DIR, "settings.json")

STATUS_ICONS = {
    "success": "✅",
    "failed": "❌",
    "pending": "⏳",
    "delivered": "📬",
}


@dataclass
class HistoryEntry:
    file_name: str
    file_path: str
    title: str
    author: str
    target_devices: List[str]
    status: str  # success / failed
    error: Optional[str] = None
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()

    @property
    def formatted_time(self) -> str:
        try:
            dt = datetime.fromisoformat(self.timestamp)
            return dt.strftime("%m-%d %H:%M")
        except ValueError:
            return self.timestamp

    @property
    def status_icon(self) -> str:
        return STATUS_ICONS.get(self.status, "📄")


class History:
    """发送历史管理器."""

    def __init__(self):
        self.entries: List[HistoryEntry] = []
        self._load()

    def add(self, entry: HistoryEntry) -> None:
        self.entries.insert(0, entry)
        self._trim()
        self._save()

    def get_all(self) -> List[HistoryEntry]:
        return list(self.entries)

    def clear(self) -> None:
        self.entries.clear()
        self._save()

    def _trim(self, max_entries: int = 200) -> None:
        if len(self.entries) > max_entries:
            self.entries = self.entries[:max_entries]

    def _load(self) -> None:
        if not os.path.exists(HISTORY_FILE):
            return
        try:
            with open(HISTORY_FILE) as f:
                data = json.load(f)
            for item in data:
                self.entries.append(HistoryEntry(**item))
        except (json.JSONDecodeError, KeyError, TypeError):
            self.entries = []

    def _save(self) -> None:
        os.makedirs(os.path.dirname(HISTORY_FILE), exist_ok=True)
        data = []
        for entry in self.entries:
            d = {}
            for f in fields(entry):
                d[f.name] = getattr(entry, f.name)
            data.append(d)
        with open(HISTORY_FILE, "w") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)


# ── 凭证管理 ──

def save_credentials(device_info_dict: dict) -> None:
    os.makedirs(HISTORY_DIR, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(device_info_dict, f, indent=2)


def load_credentials() -> Optional[dict]:
    if not os.path.exists(CONFIG_FILE):
        return None
    try:
        with open(CONFIG_FILE) as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return None


def delete_credentials() -> None:
    if os.path.exists(CONFIG_FILE):
        os.remove(CONFIG_FILE)


# ── 设置持久化 ──

DEFAULT_SETTINGS = {
    "archive": True,
    "author": "",
    "device_selections": {},  # serial -> bool
}


def load_settings() -> dict:
    if not os.path.exists(SETTINGS_FILE):
        return dict(DEFAULT_SETTINGS)
    try:
        with open(SETTINGS_FILE) as f:
            data = json.load(f)
        merged = dict(DEFAULT_SETTINGS)
        merged.update(data)
        return merged
    except (json.JSONDecodeError, FileNotFoundError):
        return dict(DEFAULT_SETTINGS)


def save_settings(**kwargs) -> None:
    current = load_settings()
    current.update(kwargs)
    os.makedirs(HISTORY_DIR, exist_ok=True)
    with open(SETTINGS_FILE, "w") as f:
        json.dump(current, f, indent=2)


def reset_settings() -> None:
    if os.path.exists(SETTINGS_FILE):
        os.remove(SETTINGS_FILE)


# ── 历史面板 (内嵌 Amazon 风格) ──

COL_STATUS = 0
COL_NAME = 1
COL_FILE = 2
COL_TIME = 3


class HistoryPanel(QDialog):
    """最近发送的文件 — 面板."""

    def __init__(self, history: History, parent=None):
        super().__init__(parent)
        self._history = history
        self.setWindowTitle("最近发送的文件")
        self.setMinimumSize(650, 400)
        self.resize(720, 460)
        self.setAttribute(Qt.WA_DeleteOnClose)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)

        # 标题
        title_row = QHBoxLayout()
        title = QLabel("📄 最近发送的文件")
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title.setFont(title_font)
        title_row.addWidget(title)
        title_row.addStretch()

        amazon_btn = QPushButton("🔗 查看全部 (Amazon)")
        amazon_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://www.amazon.com/gp/sendtokindle"))
        )
        title_row.addWidget(amazon_btn)
        layout.addLayout(title_row)

        # 说明
        hint = QLabel("最近发送到 Kindle 的文件记录。发送状态仅反映上传结果，投递状态请以 Amazon 页面为准。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #666; font-size: 12px; margin-bottom: 6px;")
        layout.addWidget(hint)

        # 表格
        self._table = QTableWidget(0, 4)
        self._table.setHorizontalHeaderLabels(["状态", "文件名", "格式", "时间"])
        self._table.horizontalHeader().setSectionResizeMode(COL_NAME, QHeaderView.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(COL_FILE, QHeaderView.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(COL_STATUS, QHeaderView.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(COL_TIME, QHeaderView.ResizeToContents)
        self._table.setSelectionBehavior(QTableWidget.SelectRows)
        self._table.setEditTriggers(QTableWidget.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.setAlternatingRowColors(True)
        self._table.setStyleSheet("""
            QTableWidget { border: 1px solid #ddd; border-radius: 4px; }
            QTableWidget::item { padding: 6px 8px; }
        """)
        layout.addWidget(self._table, stretch=1)

        # 底栏
        bottom = QHBoxLayout()
        self._count_label = QLabel("")
        bottom.addWidget(self._count_label)
        bottom.addStretch()

        clear_btn = QPushButton("清空本地记录")
        clear_btn.clicked.connect(self._clear_history)
        clear_btn.setStyleSheet("color: #999; font-size: 11px;")
        bottom.addWidget(clear_btn)

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.close)
        bottom.addWidget(close_btn)
        layout.addLayout(bottom)

        self._refresh()

    def _refresh(self):
        entries = self._history.get_all()
        self._table.setRowCount(len(entries))

        success_count = sum(1 for e in entries if e.status == "success")

        for i, e in enumerate(entries):
            # 状态图标
            icon_item = QTableWidgetItem(e.status_icon)
            icon_item.setTextAlignment(Qt.AlignCenter)
            if e.status == "success":
                icon_item.setToolTip("发送成功")
            elif e.status == "failed":
                icon_item.setToolTip(f"失败: {e.error or ''}")
            self._table.setItem(i, COL_STATUS, icon_item)

            # 文件名
            name_item = QTableWidgetItem(e.file_name)
            name_item.setToolTip(
                f"标题: {e.title}\n作者: {e.author or '未知'}\n" +
                (f"错误: {e.error}" if e.error else "")
            )
            if e.status == "success":
                name_item.setForeground(QColor("#1a1a1a"))
            else:
                name_item.setForeground(QColor("#cc3333"))
            self._table.setItem(i, COL_NAME, name_item)

            # 格式
            ext = os.path.splitext(e.file_name)[1].upper() or "?"
            self._table.setItem(i, COL_FILE, QTableWidgetItem(ext))

            # 时间
            time_item = QTableWidgetItem(e.formatted_time)
            time_item.setTextAlignment(Qt.AlignCenter)
            self._table.setItem(i, COL_TIME, time_item)

        self._count_label.setText(
            f"共 {len(entries)} 条记录  |  ✅ {success_count} 成功  |  ❌ {len(entries) - success_count} 失败"
        )

    def _clear_history(self):
        from PySide6.QtWidgets import QMessageBox
        reply = QMessageBox.question(
            self, "清空记录", "确定要清空所有本地发送记录吗？",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self._history.clear()
            self._refresh()


class HistoryWidget(QWidget):
    """最近发送文件面板 — 可嵌入 QTabWidget 的组件版."""

    COL_STATUS = 0
    COL_NAME = 1
    COL_FILE = 2
    COL_TIME = 3

    def __init__(self, history: History, parent=None):
        super().__init__(parent)
        self._history = history

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)

        # 顶栏
        top = QHBoxLayout()
        title = QLabel("📄 最近发送的文件")
        tf = QFont()
        tf.setPointSize(16)
        tf.setBold(True)
        title.setFont(tf)
        top.addWidget(title)
        top.addStretch()

        amazon_btn = QPushButton("🔗 查看全部 (Amazon)")
        amazon_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://www.amazon.com/gp/sendtokindle"))
        )
        top.addWidget(amazon_btn)
        layout.addLayout(top)

        hint = QLabel("最近发送到 Kindle 的文件。发送成功仅代表上传完成，投递状态请以 Amazon 页面为准。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #888; font-size: 12px; margin-bottom: 4px;")
        layout.addWidget(hint)

        # 表格
        self._table = QTableWidget(0, 4)
        self._table.setHorizontalHeaderLabels(["状态", "文件名", "格式", "时间"])
        self._table.horizontalHeader().setSectionResizeMode(self.COL_NAME, QHeaderView.Stretch)
        for col in [self.COL_STATUS, self.COL_FILE, self.COL_TIME]:
            self._table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeToContents)
        self._table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.setAlternatingRowColors(True)
        layout.addWidget(self._table, stretch=1)

        # 底栏
        bottom = QHBoxLayout()
        self._count_label = QLabel("")
        self._count_label.setStyleSheet("color: #666; font-size: 12px;")
        bottom.addWidget(self._count_label)
        bottom.addStretch()
        clear_btn = QPushButton("🗑️ 清空记录")
        clear_btn.clicked.connect(self._clear_history)
        clear_btn.setStyleSheet("color: #999; font-size: 11px;")
        bottom.addWidget(clear_btn)
        layout.addLayout(bottom)

        self.refresh()

    def refresh(self):
        entries = self._history.get_all()
        self._table.setRowCount(len(entries))
        success = sum(1 for e in entries if e.status == "success")

        for i, e in enumerate(entries):
            icon = QTableWidgetItem(e.status_icon)
            icon.setTextAlignment(Qt.AlignCenter)
            icon.setToolTip(f"{'成功' if e.status == 'success' else '失败'}" + (f": {e.error}" if e.error else ""))
            self._table.setItem(i, self.COL_STATUS, icon)

            name = QTableWidgetItem(e.file_name)
            name.setToolTip(f"标题: {e.title} | 作者: {e.author or '未知'}" + (f"\n错误: {e.error}" if e.error else ""))
            if e.status != "success":
                name.setForeground(QColor("#cc3333"))
            self._table.setItem(i, self.COL_NAME, name)

            ext = os.path.splitext(e.file_name)[1].upper() or "?"
            self._table.setItem(i, self.COL_FILE, QTableWidgetItem(ext))

            time_item = QTableWidgetItem(e.formatted_time)
            time_item.setTextAlignment(Qt.AlignCenter)
            self._table.setItem(i, self.COL_TIME, time_item)

        self._count_label.setText(
            f"共 {len(entries)} 条  |  ✅ {success} 成功  |  ❌ {len(entries) - success} 失败"
        )

    def _clear_history(self):
        reply = QMessageBox.question(
            self, "清空记录", "确定清空所有本地发送记录吗？",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self._history.clear()
            self.refresh()
