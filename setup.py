#!/usr/bin/env python3
"""py2app 打包配置 — 构建 macOS .app 包.

用法:
    python setup.py py2app   # 构建 .app
    python setup.py py2app -A # 别名模式 (快速开发)
"""

from setuptools import setup

APP = ["gui/app.py"]
DATA_FILES = []
OPTIONS = {
    "argv_emulation": False,
    "packages": ["kindle", "gui", "rsa", "requests", "PySide6"],
    "excludes": [
        "tkinter", "tcl", "matplotlib", "PIL", "numpy",
        "notebook", "jupyter", "ipython",
    ],
    "iconfile": "resources/icon.icns",
    "plist": {
        "CFBundleName": "Send to Kindle",
        "CFBundleDisplayName": "Send to Kindle",
        "CFBundleIdentifier": "com.kindle.send",
        "CFBundleVersion": "1.0.0",
        "CFBundleShortVersionString": "1.0.0",
        "LSMinimumSystemVersion": "10.15",
        "NSHighResolutionCapable": True,
        "LSUIElement": False,
        "NSHumanReadableCopyright": "基于逆向工程 API 协议的非官方客户端",
    },
    "resources": [],
}

setup(
    name="Send to Kindle",
    version="1.0.0",
    app=APP,
    data_files=DATA_FILES,
    options={"py2app": OPTIONS},
    setup_requires=["py2app"],
)
