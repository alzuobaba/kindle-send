#!/usr/bin/env python3
"""Send to Kindle — macOS 原生 GUI 应用入口."""

import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QIcon, QPalette
from PySide6.QtWidgets import QApplication

from gui.main_window import MainWindow


def _is_dark_mode(app: QApplication) -> bool:
    return app.palette().color(QPalette.Window).lightness() < 128


def _light_stylesheet() -> str:
    return """
    QMainWindow { background-color: #f5f5f7; }
    QGroupBox {
        font-weight: 600;
        border: 1px solid #d0d0d0;
        border-radius: 6px;
        margin-top: 6px;
        padding-top: 10px;
    }
    QGroupBox::title {
        subcontrol-origin: margin;
        left: 10px;
        padding: 0 5px;
    }
    QPushButton {
        padding: 6px 16px;
        border-radius: 5px;
        border: 1px solid #c0c0c0;
        background-color: #ffffff;
    }
    QPushButton:hover { background-color: #e8e8ed; }
    QPushButton:pressed { background-color: #d0d0d5; }
    QPushButton:disabled { color: #999; background-color: #f0f0f0; }
    QTableWidget {
        border: 1px solid #d0d0d0;
        border-radius: 4px;
        background-color: white;
        alternate-background-color: #f8f8fa;
    }
    QTableWidget::item { padding: 4px 6px; }
    QHeaderView::section {
        background-color: #f0f0f2;
        padding: 6px; border: none;
        border-bottom: 1px solid #d0d0d0;
        font-weight: 600;
    }
    QProgressBar {
        border: 1px solid #d0d0d0;
        border-radius: 4px;
        text-align: center;
        background-color: #f0f0f0;
    }
    QProgressBar::chunk { background-color: #007AFF; border-radius: 3px; }
    QLineEdit {
        padding: 5px 8px;
        border: 1px solid #c0c0c0;
        border-radius: 4px;
        background-color: white;
    }
    QLineEdit:focus { border-color: #007AFF; }
    QListWidget {
        border: 1px solid #d0d0d0;
        border-radius: 4px;
        background-color: white;
    }
    QTabWidget::pane { border: none; background: transparent; }
    QTabBar::tab {
        padding: 8px 18px;
        border: none;
        font-weight: 500;
    }
    QTabBar::tab:selected {
        border-bottom: 2px solid #007AFF;
        color: #007AFF;
    }
    """


def _dark_stylesheet() -> str:
    return """
    QMainWindow { background-color: #1e1e1e; }
    QGroupBox {
        font-weight: 600;
        border: 1px solid #3a3a3a;
        border-radius: 6px;
        margin-top: 6px;
        padding-top: 10px;
        color: #e0e0e0;
    }
    QGroupBox::title {
        subcontrol-origin: margin;
        left: 10px;
        padding: 0 5px;
    }
    QPushButton {
        padding: 6px 16px;
        border-radius: 5px;
        border: 1px solid #3a3a3a;
        background-color: #2a2a2a;
        color: #e0e0e0;
    }
    QPushButton:hover { background-color: #3a3a3a; }
    QPushButton:pressed { background-color: #4a4a4a; }
    QPushButton:disabled { color: #666; background-color: #1e1e1e; }
    QTableWidget {
        border: 1px solid #3a3a3a;
        border-radius: 4px;
        background-color: #252525;
        alternate-background-color: #2a2a2a;
        color: #e0e0e0;
    }
    QTableWidget::item { padding: 4px 6px; }
    QHeaderView::section {
        background-color: #2a2a2a;
        padding: 6px; border: none;
        border-bottom: 1px solid #3a3a3a;
        font-weight: 600;
        color: #e0e0e0;
    }
    QProgressBar {
        border: 1px solid #3a3a3a;
        border-radius: 4px;
        text-align: center;
        background-color: #2a2a2a;
        color: #e0e0e0;
    }
    QProgressBar::chunk { background-color: #0a84ff; border-radius: 3px; }
    QLineEdit {
        padding: 5px 8px;
        border: 1px solid #3a3a3a;
        border-radius: 4px;
        background-color: #252525;
        color: #e0e0e0;
    }
    QLineEdit:focus { border-color: #0a84ff; }
    QListWidget {
        border: 1px solid #3a3a3a;
        border-radius: 4px;
        background-color: #252525;
        color: #e0e0e0;
    }
    QTabWidget::pane { border: none; background: transparent; }
    QTabBar::tab {
        padding: 8px 18px;
        border: none;
        font-weight: 500;
        color: #999;
    }
    QTabBar::tab:selected {
        border-bottom: 2px solid #0a84ff;
        color: #0a84ff;
    }
    QLabel { color: #e0e0e0; }
    QCheckBox { color: #e0e0e0; }
    QStatusBar { color: #999; }
    QMenuBar { color: #e0e0e0; }
    QMenu {
        background-color: #2a2a2a;
        color: #e0e0e0;
        border: 1px solid #3a3a3a;
    }
    QMenu::item:selected { background-color: #0a84ff; color: white; }
    """


def _get_theme_stylesheet(dark: bool) -> str:
    return _dark_stylesheet() if dark else _light_stylesheet()


def set_theme(app: QApplication, dark: bool):
    """应用主题, 不通知子窗口 (调色板已自动变化)."""
    app.setStyleSheet(_get_theme_stylesheet(dark))


def main():
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("Send to Kindle")
    app.setOrganizationName("KindleSend")
    app.setApplicationVersion("1.2.0")

    # 应用图标
    icon_path = os.path.join(project_root, "resources", "icon.icns")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    app.setStyle("Fusion")

    font = QFont()
    font.setFamilies([".AppleSystemUIFont", "SF Pro", "Helvetica Neue", "Arial"])
    font.setPointSize(13)
    app.setFont(font)

    # 初始主题: 跟随系统
    set_theme(app, _is_dark_mode(app))

    # 监听系统主题变化 (macOS Dark/Light 切换)
    app.paletteChanged.connect(lambda: set_theme(app, _is_dark_mode(app)))

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
