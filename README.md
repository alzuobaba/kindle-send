# Send to Kindle — macOS 客户端

非官方 Amazon Send to Kindle macOS 客户端。轻量、原生界面、比官方好用。

## 特性

- ✅ 原生 macOS 界面 (PySide6 + Fusion 风格)
- ✅ 拖拽文件到窗口直接发送
- ✅ 批量多选发送 + 右键菜单
- ✅ 支持 PDF / EPUB / DOCX / TXT / RTF / HTML / 图片
- ✅ 自动识别 Kindle 设备（竖排列表）
- ✅ 同时添加到云端图书馆
- ✅ 暗色/亮色主题自动跟随系统
- ✅ 自动记住设备选择、作者等设置
- ✅ 最近发送记录面板
- ✅ Finder 右键快速发送 (CLI + Quick Action)
- ✅ 200MB 大文件支持（比邮箱方式更稳定）

## 快速开始

```bash
# 1. 安装依赖
uv venv --python 3.13
uv pip install PySide6 rsa requests

# 2. 启动
uv run python3 gui/app.py

# 3. 登录 → 拖文件 → 发送
```

## 打包独立 .app

```bash
# 一步构建 (83MB 自包含 .app)
uv run python3 setup.py

# 构建并安装到 /Applications
uv run python3 setup.py install
```

无需 Python 环境即可运行。支持 arm64 (Apple Silicon) 和 x86_64 (Intel)。

## 首次使用

1. 启动应用
2. 点击菜单 **账户 → 登录 Amazon**
3. 浏览器中打开 Amazon 登录页，完成登录
4. 复制浏览器地址栏的完整 URL 粘贴回应用
5. 自动注册设备，开始发送文件

## Finder 右键发送

安装 Quick Action 后，在 Finder 中右键文件 → **快速操作 → Send to Kindle**：

```bash
# 双击安装
open resources/Send\ to\ Kindle.workflow
```

或在系统设置中 **键盘 → 键盘快捷键 → 服务** 中启用。

## CLI 命令

```bash
# 发送文件到所有 Kindle 设备
uv run python3 -m kindle.cli send file.pdf file2.epub

# 列出已注册的设备
uv run python3 -m kindle.cli devices
```

## 项目结构

```
├── kindle/           # 核心协议库 (OAuth2 / RSA 签名 / API)
├── gui/              # 图形界面 (PySide6)
│   ├── app.py        # 入口
│   ├── main_window.py
│   ├── workers.py    # 后台线程
│   ├── settings_dialog.py
│   └── history.py    # 发送历史 + 设置持久化
├── resources/        # 图标
├── setup.py          # PyInstaller 构建脚本
└── pyproject.toml
```

## 技术原理

基于逆向工程 Amazon Send to Kindle 内部 HTTP API：
- OAuth2 PKCE 认证流程
- RSA 自定义签名 (ADP-Request-Digest)
- 三步上传: GetUploadUrl → PUT → SendToKindle

感谢以下开源项目的研究成果：
- [stkclient](https://github.com/maxdjohnson/stkclient) (MIT)
- [kindlecli](https://github.com/juange87/kindlecli) (MIT)

## 开源协议

MIT
