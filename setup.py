#!/usr/bin/env python3
"""构建脚本 — 使用 PyInstaller 打包 macOS .app.

用法:
    uv run python3 setup.py          # 构建 .app
    uv run python3 setup.py install  # 构建并安装到 /Applications
    uv run python3 setup.py clean    # 清理构建产物
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).parent
DIST = PROJECT / "dist"
APP_NAME = "Send to Kindle"
APP_BUNDLE = DIST / f"{APP_NAME}.app"
APPS_DIR = Path("/Applications")

# PyInstaller 排除列表: 不必要的 Qt 模块 (~40个)
EXCLUDE_MODULES = [
    "PySide6.Qt3DAnimation", "PySide6.Qt3DCore", "PySide6.Qt3DExtras",
    "PySide6.Qt3DInput", "PySide6.Qt3DLogic", "PySide6.Qt3DRender",
    "PySide6.QtBluetooth", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "PySide6.QtDesigner", "PySide6.QtGraphs", "PySide6.QtHelp",
    "PySide6.QtHttpServer", "PySide6.QtLocation", "PySide6.QtMultimedia",
    "PySide6.QtNfc", "PySide6.QtPdf", "PySide6.QtPositioning",
    "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuick3D",
    "PySide6.QtRemoteObjects", "PySide6.QtScxml", "PySide6.QtSensors",
    "PySide6.QtSerialBus", "PySide6.QtSerialPort", "PySide6.QtSql",
    "PySide6.QtSvg", "PySide6.QtTest", "PySide6.QtTextToSpeech",
    "PySide6.QtWebChannel", "PySide6.QtWebEngineCore", "PySide6.QtWebSockets",
    "PySide6.QtWebView",
]


def build():
    """使用 PyInstaller 构建 .app."""
    print("=" * 50)
    print(f"  Building {APP_NAME} v1.2.0")
    print("=" * 50)

    # 检查依赖
    try:
        import PyInstaller  # noqa
    except ImportError:
        print("Installing PyInstaller...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])

    # 清理旧构建
    clean()

    # 构建命令
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name", APP_NAME,
        "--windowed",
        "--icon", str(PROJECT / "resources/icon.icns"),
        "--add-data", f"kindle{os.pathsep}kindle",
        "--add-data", f"gui{os.pathsep}gui",
        "--noconfirm",
    ]
    for mod in EXCLUDE_MODULES:
        cmd.extend(["--exclude-module", mod])
    cmd.append(str(PROJECT / "gui/app.py"))

    subprocess.check_call(cmd, cwd=PROJECT)

    # 清理 PyInstaller 脚手架
    for p in ["build", f"{APP_NAME}.spec"]:
        path = PROJECT / p
        if path.exists():
            shutil.rmtree(path) if path.is_dir() else path.unlink()

    print()
    print(f"✅ Build complete: {APP_BUNDLE}")
    size = _size(APP_BUNDLE)
    print(f"   Size: {size}")


def install():
    """构建并安装到 /Applications."""
    if not APP_BUNDLE.exists():
        build()
    apps = APPS_DIR / f"{APP_NAME}.app"
    if apps.exists():
        shutil.rmtree(apps)
    shutil.copytree(str(APP_BUNDLE), str(apps))
    print(f"✅ Installed to: {apps}")


def clean():
    """清理构建产物."""
    for p in [DIST, PROJECT / "build", PROJECT / f"{APP_NAME}.spec"]:
        if p.exists():
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    print("Cleaned build artifacts")


def _size(path) -> str:
    total = sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
    for unit in ["B", "KB", "MB", "GB"]:
        if total < 1024:
            return f"{total:.0f}{unit}"
        total /= 1024
    return f"{total:.0f}GB"


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    {"build": build, "install": install, "clean": clean}.get(cmd, build)()
