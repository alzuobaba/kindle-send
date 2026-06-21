"""设置对话框 — 登录管理、设备管理."""

from typing import List, Optional

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtWidgets import (
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from kindle.auth import OAuth2
from kindle.models import DeviceInfo
from gui.workers import LoginWorker


class LoginDialog(QDialog):
    """登录 Amazon 账号向导."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("登录 Amazon")
        self.setMinimumSize(600, 480)
        self._auth = OAuth2()
        self._device_info: Optional[DeviceInfo] = None
        self._worker: Optional[LoginWorker] = None

        layout = QVBoxLayout(self)

        # 标题
        title = QLabel("登录 Amazon 账号")
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title.setFont(title_font)
        layout.addWidget(title)

        layout.addWidget(QLabel(
            "Send to Kindle 需要登录 Amazon 账号才能发送文件到您的 Kindle 设备。\n"
            "此操作仅需一次，之后凭证会安全保存在本地。\n"
            "使用 VPN 时请确保能访问 amazon.com。"
        ))

        # Step 1
        step1_box = QGroupBox("步骤 1: 打开 Amazon 登录页面")
        step1_layout = QVBoxLayout(step1_box)

        self._url_display = QTextEdit()
        self._url_display.setReadOnly(True)
        self._url_display.setMaximumHeight(80)
        self._url_display.setTextInteractionFlags(
            Qt.TextSelectableByMouse
        )
        step1_layout.addWidget(QLabel("请在浏览器中打开以下链接 (右键复制):"))
        step1_layout.addWidget(self._url_display)

        open_btn = QPushButton("🌐 在浏览器中打开")
        open_btn.clicked.connect(self._open_signin_url)
        step1_layout.addWidget(open_btn)

        layout.addWidget(step1_box)

        # Step 2
        step2_box = QGroupBox("步骤 2: 粘贴重定向 URL")
        step2_layout = QVBoxLayout(step2_box)

        step2_layout.addWidget(QLabel(
            "登录完成后，浏览器会跳转到 amazon.com 页面。\n"
            "请复制浏览器**地址栏**的完整 URL，粘贴到下方输入框:"
        ))

        self._redirect_input = QLineEdit()
        self._redirect_input.setPlaceholderText("https://www.amazon.com/gp/sendtokindle?openid.oa2.authorization_code=...")
        step2_layout.addWidget(self._redirect_input)

        self._error_label = QLabel("")
        self._error_label.setStyleSheet("color: red;")
        self._error_label.setWordWrap(True)
        step2_layout.addWidget(self._error_label)

        layout.addWidget(step2_box)

        # Progress
        self._progress = QProgressBar()
        self._progress.setVisible(False)
        layout.addWidget(self._progress)

        # Buttons
        btn_layout = QHBoxLayout()

        self._login_btn = QPushButton("🔑 完成登录")
        self._login_btn.clicked.connect(self._do_login)
        self._login_btn.setDefault(True)

        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)

        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(self._login_btn)
        layout.addLayout(btn_layout)

        # 预填充登录 URL
        signin_url = self._auth.get_signin_url()
        self._url_display.setPlainText(signin_url)

    @property
    def device_info(self) -> Optional[DeviceInfo]:
        return self._device_info

    def _open_signin_url(self):
        QDesktopServices.openUrl(self._auth.get_signin_url())

    def _do_login(self):
        redirect_url = self._redirect_input.text().strip()
        if not redirect_url:
            self._error_label.setText("请先登录 Amazon，并把浏览器地址栏的完整 URL 粘贴过来")
            return

        self._login_btn.setEnabled(False)
        self._progress.setVisible(True)
        self._progress.setRange(0, 0)  # 不确定进度
        self._error_label.setText("")

        # 在后台线程完成认证
        self._worker = LoginWorker(self._auth, redirect_url)
        self._worker.finished.connect(self._on_login_success)
        self._worker.error.connect(self._on_login_error)
        self._worker.start()

    def _on_login_success(self, device_info: DeviceInfo):
        self._device_info = device_info
        self._progress.setRange(0, 100)
        self._progress.setValue(100)
        QMessageBox.information(
            self, "登录成功",
            f"欢迎 {device_info.name}！\n已成功注册设备，可以开始发送文件了。"
        )
        self.accept()

    def _on_login_error(self, error_msg: str):
        self._error_label.setText(error_msg[:300])  # 截断过长错误
        self._login_btn.setEnabled(True)
        self._progress.setVisible(False)


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("关于 Send to Kindle")
        self.setFixedSize(420, 300)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)

        title = QLabel("Send to Kindle")
        title_font = QFont()
        title_font.setPointSize(20)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        layout.addWidget(QLabel("Version 1.0.0"))
        layout.addWidget(QLabel(
            "非官方 Amazon Send to Kindle macOS 客户端\n"
            "基于逆向工程 API 协议开发"
        ))
        layout.addStretch()

        credits = QLabel(
            "基于以下开源项目:\n"
            "• stkclient (MIT) — maxdjohnson\n"
            "• kindlecli (MIT) — juange87"
        )
        credits.setAlignment(Qt.AlignCenter)
        credits.setStyleSheet("color: gray; font-size: 11px;")
        layout.addWidget(credits)

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignCenter)
