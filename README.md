# Send to Kindle — macOS 客户端

非官方 Amazon Send to Kindle macOS 客户端。轻量、原生界面、比官方好用。

## 特性

- ✅ 原生 macOS 界面 (PySide6)
- ✅ 拖拽文件到窗口直接发送
- ✅ 批量文件队列发送
- ✅ 支持 PDF / EPUB / DOCX / TXT / RTF / HTML / 图片格式
- ✅ 自动选取 Kindle 设备
- ✅ 实时进度显示 + macOS 通知
- ✅ 发送历史记录
- ✅ 多个 Kindle 设备同时发送
- ✅ 200MB 大文件支持（比邮箱方式更稳定）

## 快速开始

```bash
# 1. 进入项目目录
cd sendtokindle

# 2. 创建虚拟环境并安装依赖
uv venv
uv pip install -e .

# 3. 启动
uv run python3 gui/app.py
```

## 首次使用

1. 启动应用
2. 点击菜单栏 **账户 → 登录 Amazon**
3. 浏览器中打开 Amazon 登录页，完成登录
4. 复制浏览器地址栏的 URL 粘贴回应用
5. 自动注册设备，开始发送文件

## 打包为 .app

```bash
# 安装 py2app
uv pip install py2app

# 打包
uv run python3 setup.py py2app

# 在 dist/Send to Kindle.app 找到应用
open dist/Send to Kindle.app
```

## 手动打包

```bash
mkdir -p dist/Send\ to\ Kindle.app/Contents/MacOS
mkdir -p dist/Send\ to\ Kindle.app/Contents/Resources

# 复制 Python 启动脚本
cat > dist/Send\ to\ Kindle.app/Contents/MacOS/SendToKindle << 'EOF'
#!/bin/bash
DIR="$(cd "$(dirname "$0")/../Resources" && pwd)"
cd "$DIR"
exec /usr/bin/python3 -m gui.app
EOF

chmod +x dist/Send\ to\ Kindle.app/Contents/MacOS/SendToKindle

# 复制资源
cp -r gui kindle resources dist/Send\ to\ Kindle.app/Contents/Resources/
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
