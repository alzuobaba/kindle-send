"""Send to Kindle 主窗口."""

import os
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtGui import (
    QAction, QColor, QCursor, QDragEnterEvent, QDropEvent, QFont,
    QIcon, QPalette,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QStatusBar,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from kindle.api import SUPPORTED_FORMATS, Client
from kindle.models import DeviceInfo, OwnedDevice
from gui.history import (
    CONFIG_FILE, HISTORY_DIR, History, HistoryEntry,
    load_credentials, load_settings, save_credentials,
    save_settings, delete_credentials,
)
from gui.settings_dialog import AboutDialog, LoginDialog
from gui.workers import DevicesWorker, LogoutWorker, SendWorker

COL_FILE = 0
COL_SIZE = 1
COL_FORMAT = 2
COL_STATUS = 3

STATUS_READY = "✅ 就绪"
STATUS_QUEUED = "⏳ 排队中"
STATUS_SENDING = "📤 发送中"
STATUS_DONE = "✅ 完成"
STATUS_FAILED = "❌ 失败"


class DropZone(QFrame):
    """可拖拽放置区域 (自动适配暗色模式)."""

    files_dropped = Signal(list)  # List[Path]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._updating_style = False
        self.setAcceptDrops(True)
        self.setFrameShape(QFrame.StyledPanel)
        self.setMinimumHeight(120)
        self._apply_style()

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)

        self._label = QLabel("📥 拖拽文件到这里\n或点击选择文件")
        self._label.setAlignment(Qt.AlignCenter)
        font = QFont()
        font.setPointSize(14)
        self._label.setFont(font)
        layout.addWidget(self._label)

    # ── 主题适配 ──

    def changeEvent(self, event):
        if event.type() == event.Type.PaletteChange and not self._updating_style:
            self._apply_style()
        super().changeEvent(event)

    def _is_dark(self) -> bool:
        return self.palette().color(QPalette.Window).lightness() < 128

    def _apply_style(self, hover=False, drag_over=False):
        self._updating_style = True
        try:
            p = self.palette()
            if drag_over:
                border = "#007AFF"
                bg = "#e8f0ff" if not self._is_dark() else "#1a3a5c"
            elif hover:
                border = "#007AFF"
                bg = "#f0f4ff" if not self._is_dark() else "#1e2e42"
            else:
                c = p.color(QPalette.Mid)
                border = c.name()
                bg = "transparent"

            self.setStyleSheet(f"""
                DropZone {{
                    border: 2px dashed {border};
                    border-radius: 10px;
                    background-color: {bg};
                }}
            """)
        finally:
            self._updating_style = False

    def enterEvent(self, event):
        self._apply_style(hover=True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._apply_style()
        super().leaveEvent(event)

    # ── 拖拽/点击 ──

    def mousePressEvent(self, event):
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择要发送的文件",
            "",
            f"支持的文件 (*.pdf *.epub *.doc *.docx *.txt *.rtf *.html *.htm *.png *.jpg *.jpeg *.bmp);;所有文件 (*)",
        )
        if files:
            self.files_dropped.emit([Path(f) for f in files])
        super().mousePressEvent(event)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._apply_style(drag_over=True)

    def dragLeaveEvent(self, event):
        self._apply_style()

    def dropEvent(self, event: QDropEvent):
        self._apply_style()
        paths = []
        for url in event.mimeData().urls():
            if url.isLocalFile():
                p = Path(url.toLocalFile())
                suffix = p.suffix.lower()
                if suffix in SUPPORTED_FORMATS:
                    paths.append(p)
        if paths:
            self.files_dropped.emit(paths)
        paths = []
        for url in event.mimeData().urls():
            if url.isLocalFile():
                p = Path(url.toLocalFile())
                suffix = p.suffix.lower()
                if suffix in SUPPORTED_FORMATS:
                    paths.append(p)
        if paths:
            self.files_dropped.emit(paths)


class MainWindow(QMainWindow):
    """Send to Kindle 主窗口."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Send to Kindle")
        self.setMinimumSize(700, 580)

        self._client: Optional[Client] = None
        self._devices: List[OwnedDevice] = []
        self._file_paths: List[Path] = []
        self._history = History()
        self._send_worker: Optional[SendWorker] = None
        self._settings = load_settings()

        self._setup_ui()
        self._restore_settings()
        self._check_credentials()

    # ── UI 构建 ──

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ── 标签页 ──
        self._tabs = QTabWidget()
        self._tabs.setDocumentMode(True)
        self._tabs.tabBar().setExpanding(False)
        layout.addWidget(self._tabs)

        # ═══ 标签页 1: 发送文件 ═══
        self._send_page = QWidget()
        send_layout = QVBoxLayout(self._send_page)
        send_layout.setSpacing(10)
        send_layout.setContentsMargins(16, 16, 16, 16)

        # 标题
        title_row = QHBoxLayout()
        title = QLabel("📚 Send to Kindle")
        tf = QFont()
        tf.setPointSize(18)
        tf.setBold(True)
        title.setFont(tf)
        title_row.addWidget(title)
        title_row.addStretch()

        self._login_badge = QLabel("○ 未登录")
        self._login_badge.setStyleSheet(
            "color: #888; font-size: 11px; padding: 2px 10px; "
            "border: 1px solid #ddd; border-radius: 10px;"
        )
        title_row.addWidget(self._login_badge)
        send_layout.addLayout(title_row)

        # Drop zone
        self._drop_zone = DropZone()
        self._drop_zone.files_dropped.connect(self._on_files_dropped)
        send_layout.addWidget(self._drop_zone)

        # 按钮工具栏
        toolbar = QHBoxLayout()
        self._add_btn = QPushButton("📄 添加文件")
        self._add_btn.clicked.connect(self._add_files_clicked)
        self._clear_btn = QPushButton("🗑️ 清空列表")
        self._clear_btn.clicked.connect(self._clear_files)
        toolbar.addWidget(self._add_btn)
        toolbar.addWidget(self._clear_btn)
        toolbar.addStretch()
        send_layout.addLayout(toolbar)

        # 文件列表（支持多选 + 右键菜单）
        self._file_table = QTableWidget(0, 4)
        self._file_table.setHorizontalHeaderLabels(["文件", "大小", "格式", "状态"])
        self._file_table.horizontalHeader().setStretchLastSection(True)
        self._file_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self._file_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._file_table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self._file_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._file_table.verticalHeader().setVisible(False)
        self._file_table.setAlternatingRowColors(True)
        self._file_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self._file_table.customContextMenuRequested.connect(self._file_table_context_menu)
        send_layout.addWidget(self._file_table, stretch=1)

        # 发送设置
        dg = QGroupBox("发送设置")
        dl = QVBoxLayout(dg)
        dl.setSpacing(6)
        dl.addWidget(QLabel("📱 发送到设备:"))

        self._device_list = QListWidget()
        self._device_list.setMaximumHeight(110)
        self._device_list.setMinimumHeight(50)
        self._device_list.itemClicked.connect(self._update_send_button)
        self._device_list.itemClicked.connect(self._save_current_settings)
        dl.addWidget(self._device_list)

        self._archive_cb = QCheckBox("📚 同时添加到云端图书馆")
        self._archive_cb.setChecked(True)
        self._archive_cb.toggled.connect(self._save_current_settings)
        dl.addWidget(self._archive_cb)

        meta_row = QHBoxLayout()
        meta_row.addWidget(QLabel("作者:"))
        self._author_input = QLineEdit()
        self._author_input.setPlaceholderText("可选")
        self._author_input.editingFinished.connect(self._save_current_settings)
        meta_row.addWidget(self._author_input)
        meta_row.addStretch()
        dl.addLayout(meta_row)
        send_layout.addWidget(dg)

        # 发送按钮 + 进度
        action_layout = QHBoxLayout()
        self._send_btn = QPushButton("📤 发送到 Kindle")
        self._send_btn.setMinimumHeight(40)
        self._send_btn.clicked.connect(self._start_send)
        self._send_btn.setEnabled(False)

        self._progress = QProgressBar()
        self._progress.setVisible(False)
        self._progress.setMinimumHeight(24)

        self._cancel_btn = QPushButton("取消")
        self._cancel_btn.setVisible(False)
        self._cancel_btn.clicked.connect(self._cancel_send)

        action_layout.addWidget(self._progress, stretch=1)
        action_layout.addWidget(self._cancel_btn)
        action_layout.addWidget(self._send_btn)
        send_layout.addLayout(action_layout)

        self._tabs.addTab(self._send_page, "📤 发送文件")

        # ═══ 标签页 2: 最近发送 ═══
        from gui.history import HistoryWidget
        self._history_widget = HistoryWidget(self._history)
        self._tabs.addTab(self._history_widget, "📄 最近发送")

        # ── 状态栏 ──
        status_bar = QStatusBar(self)
        self.setStatusBar(status_bar)
        self._status_bar = status_bar

        # ── 菜单 ──
        self._setup_menu()

    def _setup_menu(self):
        menubar = self.menuBar()

        file_menu = menubar.addMenu("文件")
        file_menu.addAction("添加文件", self._add_files_clicked)
        file_menu.addSeparator()
        file_menu.addAction("退出", self.close)

        account_menu = menubar.addMenu("账户")
        self._login_action = account_menu.addAction("登录 Amazon...")
        self._login_action.triggered.connect(self._open_login)
        self._logout_action = account_menu.addAction("注销")
        self._logout_action.triggered.connect(self._do_logout)
        self._logout_action.setEnabled(False)

        view_menu = menubar.addMenu("查看")
        view_menu.addAction("📤 发送文件").triggered.connect(lambda: self._tabs.setCurrentIndex(0))
        view_menu.addAction("📄 最近发送").triggered.connect(lambda: self._tabs.setCurrentIndex(1))
        view_menu.addSeparator()
        view_menu.addAction("🔗 Amazon 个人文档页面").triggered.connect(self._open_amazon_docs)

        help_menu = menubar.addMenu("帮助")
        help_menu.addAction("关于", self._show_about)

    # ── 认证 ──

    def _check_credentials(self):
        data = load_credentials()
        if data:
            try:
                device_info = DeviceInfo.from_json(data)
                self._client = Client(device_info)
                self._on_client_ready()
                return
            except Exception as e:
                self._status_bar.showMessage(f"加载凭证失败: {e}", 5000)

        self._status_bar.showMessage("未登录 — 请从「账户」菜单登录 Amazon", 10000)

    def _on_client_ready(self):
        self._login_badge.setText(f"● {self._client.device_info.name}")
        self._login_badge.setStyleSheet(
            "color: #1a7d3a; font-size: 11px; padding: 2px 10px; "
            "border: 1px solid #4caf50; border-radius: 10px;"
        )
        self._status_bar.showMessage(f"已登录: {self._client.device_info.name}", 10000)
        self._login_action.setEnabled(False)
        self._logout_action.setEnabled(True)
        self._fetch_devices_async()

    def _open_login(self):
        dialog = LoginDialog(self)
        if dialog.exec() == LoginDialog.Accepted and dialog.device_info:
            save_credentials(dialog.device_info.to_dict())
            self._client = Client(dialog.device_info)
            self._on_client_ready()

    def _do_logout(self):
        if self._client:
            reply = QMessageBox.question(
                self, "注销", "确定要注销设备吗？\n这将删除本地保存的凭证。",
                QMessageBox.Yes | QMessageBox.No,
            )
            if reply == QMessageBox.Yes:
                try:
                    self._client.logout()
                except Exception as e:
                    pass  # 即使注销失败也删除本地凭证
        delete_credentials()
        self._client = None
        self._login_badge.setText("○ 未登录")
        self._login_badge.setStyleSheet(
            "color: #888; font-size: 11px; padding: 2px 10px; "
            "border: 1px solid #ddd; border-radius: 10px;"
        )
        self._status_bar.showMessage("已注销", 5000)
        self._login_action.setEnabled(True)
        self._logout_action.setEnabled(False)
        self._clear_device_checkboxes()
        self._send_btn.setEnabled(False)

    # ── 设备管理 ──

    def _fetch_devices(self):
        if not self._client:
            return
        try:
            self._devices = self._client.get_owned_devices()
            self._update_device_checkboxes()
        except Exception as e:
            self._status_bar.showMessage(f"获取设备列表失败: {e}", 5000)

    def _fetch_devices_async(self):
        """后台线程获取设备列表，不阻塞 UI."""
        if not self._client:
            return
        self._status_bar.showMessage("正在获取设备列表...")
        self._worker_devices = DevicesWorker(self._client)
        self._worker_devices.finished.connect(self._on_devices_fetched)
        self._worker_devices.error.connect(self._on_devices_error)
        self._worker_devices.start()

    def _on_devices_fetched(self, devices: list):
        self._devices = devices
        self._update_device_checkboxes()
        self._status_bar.showMessage(f"已找到 {len(devices)} 个 Kindle 设备", 10000)

    def _on_devices_error(self, error_msg: str):
        self._status_bar.showMessage("获取设备列表失败", 10000)
        QMessageBox.warning(self, "设备列表错误",
            f"无法获取 Kindle 设备列表:\n\n{error_msg[:500]}")

    def _clear_device_checkboxes(self):
        self._device_list.clear()

    def _update_device_checkboxes(self):
        self._clear_device_checkboxes()
        saved_selections = self._settings.get("device_selections", {})
        for d in self._devices:
            item = QListWidgetItem(f"📱  {d.device_name}")
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            # 恢复上次勾选状态，默认勾选
            was_checked = saved_selections.get(d.device_serial_number, True)
            item.setCheckState(Qt.Checked if was_checked else Qt.Unchecked)
            item.setData(Qt.UserRole, d.device_serial_number)
            self._device_list.addItem(item)
        self._update_send_button()

    def _get_selected_devices(self) -> List[str]:
        serials = []
        for i in range(self._device_list.count()):
            item = self._device_list.item(i)
            if item.checkState() == Qt.Checked:
                serials.append(item.data(Qt.UserRole))
        return serials

    # ── 文件管理 ──

    @Slot(list)
    def _on_files_dropped(self, paths: List[Path]):
        """添加文件到列表，自动过滤不支持的格式."""
        supported = {'.pdf', '.epub', '.doc', '.docx', '.txt', '.rtf',
                     '.htm', '.html', '.png', '.gif', '.jpg', '.jpeg', '.bmp'}
        for path in paths:
            if path.suffix.lower() not in supported:
                continue
            if path not in self._file_paths:
                self._file_paths.append(path)
        self._refresh_file_table()
        self._update_send_button()

    def _add_files_clicked(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择要发送的文件",
            "",
            f"支持的文件 (*.pdf *.epub *.doc *.docx *.txt *.rtf *.html *.htm *.png *.jpg *.jpeg *.bmp);;所有文件 (*)",
        )
        if files:
            self._on_files_dropped([Path(f) for f in files])

    def _clear_files(self):
        self._file_paths.clear()
        self._file_table.setRowCount(0)
        self._update_send_button()

    def _refresh_file_table(self):
        self._file_table.setRowCount(len(self._file_paths))
        for i, path in enumerate(self._file_paths):
            name_item = QTableWidgetItem(path.name)
            name_item.setToolTip(str(path))
            self._file_table.setItem(i, COL_FILE, name_item)

            try:
                size = path.stat().st_size
                if size > 1024 * 1024:
                    size_str = f"{size / 1024 / 1024:.1f} MB"
                else:
                    size_str = f"{size / 1024:.0f} KB"
            except OSError:
                size_str = "?"
            self._file_table.setItem(i, COL_SIZE, QTableWidgetItem(size_str))

            fmt = path.suffix[1:].upper() or "?"
            self._file_table.setItem(i, COL_FORMAT, QTableWidgetItem(fmt))

            self._file_table.setItem(i, COL_STATUS, QTableWidgetItem(STATUS_READY))

    # ── 右键菜单 ──

    def _file_table_context_menu(self, pos):
        """文件列表右键菜单: 发送选中 / 移除 / 清空."""
        menu = QMenu(self)

        selected = self._file_table.selectedItems()
        if not selected:
            # 没有选中项: 添加文件 / 清空
            add_action = menu.addAction("📄 添加文件")
            add_action.triggered.connect(self._add_files_clicked)
            if self._file_paths:
                menu.addSeparator()
                clear_action = menu.addAction("🗑️ 清空列表")
                clear_action.triggered.connect(self._clear_files)
        else:
            # 有选中项: 发送选中 / 移除选中
            send_action = menu.addAction("📤 发送选中文件")
            send_action.triggered.connect(self._send_selected)
            menu.addSeparator()
            remove_action = menu.addAction("🗑️ 移除选中")
            remove_action.triggered.connect(self._remove_selected)
            menu.addSeparator()
            add_action = menu.addAction("📄 添加文件")
            add_action.triggered.connect(self._add_files_clicked)

        menu.exec(QCursor.pos())

    def _send_selected(self):
        """只发送表格中选中的文件."""
        rows = {item.row() for item in self._file_table.selectedItems()}
        selected = [self._file_paths[i] for i in sorted(rows)]
        if not selected:
            return
        self._start_send(custom_files=selected)

    def _remove_selected(self):
        """从列表中移除选中的文件."""
        rows = sorted({item.row() for item in self._file_table.selectedItems()}, reverse=True)
        for r in rows:
            if 0 <= r < len(self._file_paths):
                del self._file_paths[r]
        self._refresh_file_table()
        self._update_send_button()

    def _update_send_button(self):
        has_files = len(self._file_paths) > 0
        has_devices = any(
            self._device_list.item(i).checkState() == Qt.Checked
            for i in range(self._device_list.count())
        )
        has_client = self._client is not None
        is_not_sending = self._send_worker is None or not self._send_worker.isRunning()
        self._send_btn.setEnabled(has_files and has_devices and has_client and is_not_sending)

    # ── 设置持久化 ──

    def _restore_settings(self):
        """启动时恢复上次保存的设置."""
        self._archive_cb.setChecked(self._settings.get("archive", True))
        author = self._settings.get("author", "")
        if author:
            self._author_input.setText(author)
        # 设备勾选状态在 _update_device_checkboxes 中恢复

    def _save_current_settings(self):
        """保存当前设置到文件."""
        # 设备勾选状态 (可能尚未加载)
        selections = {}
        if self._device_list.count() > 0:
            for i in range(self._device_list.count()):
                item = self._device_list.item(i)
                if item:
                    serial = item.data(Qt.UserRole)
                    selections[serial] = item.checkState() == Qt.Checked

        save_settings(
            archive=self._archive_cb.isChecked(),
            author=self._author_input.text().strip(),
            device_selections=selections,
        )

    def closeEvent(self, event):
        self._save_current_settings()
        super().closeEvent(event)

    # ── 发送 ──

    def _start_send(self, custom_files: Optional[List[Path]] = None):
        files_to_send = custom_files if custom_files is not None else self._file_paths
        if not self._client or not files_to_send:
            return

        target_serials = self._get_selected_devices()
        if not target_serials:
            QMessageBox.warning(self, "提示", "请至少选择一个目标设备")
            return

        author = self._author_input.text().strip()
        archive = self._archive_cb.isChecked()
        self._sending_custom = custom_files is not None

        # 更新文件状态
        if not self._sending_custom:
            for i in range(self._file_table.rowCount()):
                self._file_table.item(i, COL_STATUS).setText(STATUS_QUEUED)

        self._send_btn.setEnabled(False)
        self._send_btn.setText("📤 发送中...")
        self._progress.setVisible(True)
        self._progress.setValue(0)
        self._cancel_btn.setVisible(True)
        self._add_btn.setEnabled(False)

        self._send_worker = SendWorker(
            self._client,
            list(files_to_send),
            target_serials,
            author,
            archive,
        )
        self._send_worker.progress.connect(self._on_send_progress)
        self._send_worker.file_progress.connect(self._on_file_progress)
        self._send_worker.item_finished.connect(self._on_item_finished)
        self._send_worker.all_finished.connect(self._on_all_finished)
        self._send_worker.error.connect(self._on_send_error)
        self._send_worker.start()

    def _cancel_send(self):
        if self._send_worker and self._send_worker.isRunning():
            self._send_worker.terminate()
            self._send_worker.wait(3000)
        self._reset_send_ui()
        self._status_bar.showMessage("发送已取消", 3000)

    @Slot(str, float)
    def _on_send_progress(self, message: str, percent: float):
        self._progress.setValue(int(percent * 100))
        self._status_bar.showMessage(message)

    @Slot(str, float)
    def _on_file_progress(self, file_name: str, file_percent: float):
        for i in range(self._file_table.rowCount()):
            if self._file_table.item(i, COL_FILE).text() == file_name:
                self._file_table.item(i, COL_STATUS).setText(
                    STATUS_SENDING if file_percent < 1.0 else STATUS_DONE
                )
                break

    @Slot(str, str)
    def _on_item_finished(self, file_name: str, status: str):
        for i in range(self._file_table.rowCount()):
            if self._file_table.item(i, COL_FILE).text() == file_name:
                if status == "success":
                    self._file_table.item(i, COL_STATUS).setText(STATUS_DONE)
                else:
                    self._file_table.item(i, COL_STATUS).setText(STATUS_FAILED)
                break

    @Slot(list)
    def _on_all_finished(self, results: list):
        self._status_bar.showMessage(f"全部完成 — 成功 {sum(1 for r in results if r['status']=='success')}/{len(results)}", 10000)

        # 记录历史
        for r in results:
            entry = HistoryEntry(
                file_name=r["file"],
                file_path="",
                title=r["file"],
                author=self._author_input.text().strip(),
                target_devices=self._get_selected_devices(),
                status=r["status"],
                error=r.get("error"),
            )
            self._history.add(entry)

        # 刷新历史标签页
        self._history_widget.refresh()

        # 如果是发送指定文件(右键发送选中)，不清除主列表
        if not getattr(self, '_sending_custom', False):
            self._file_paths.clear()
            self._refresh_file_table()
        self._sending_custom = False

        self._reset_send_ui()

    @Slot(str)
    def _on_send_error(self, error_msg: str):
        QMessageBox.critical(self, "发送失败", error_msg)
        self._reset_send_ui()

    def _reset_send_ui(self):
        self._send_btn.setText("📤 发送到 Kindle")
        self._send_btn.setEnabled(True)
        self._progress.setVisible(False)
        self._cancel_btn.setVisible(False)
        self._add_btn.setEnabled(True)
        self._update_send_button()
        self._send_worker = None

    # ── 其他功能 ──

    @staticmethod
    def _open_amazon_docs():
        """在浏览器中打开 Amazon 个人文档页面."""
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl("https://www.amazon.com/gp/sendtokindle"))

    def _show_about(self):
        AboutDialog(self).exec()
