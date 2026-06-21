#!/usr/bin/env python3
"""Command-line interface: 从 Finder 右键快速发送文件到 Kindle.

用法:
    uv run python3 -m kindle.cli send file1.pdf file2.epub ...
    uv run python3 -m kindle.cli devices
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import List, Optional

# 项目根路径 (-m kindle.cli 运行时工作目录即为项目根目录)
_project_root = os.getcwd()

HISTORY_DIR = os.path.join(str(Path.home()), ".config", "kindle-send")
CONFIG_FILE = os.path.join(HISTORY_DIR, "client.json")


def _load_client():
    from kindle.api import Client
    from kindle.models import DeviceInfo

    if not os.path.exists(CONFIG_FILE):
        print("❌ 未登录。请先打开 Send to Kindle 应用并登录 Amazon 账号。")
        sys.exit(1)

    with open(CONFIG_FILE) as f:
        data = json.load(f)
    device_info = DeviceInfo.from_json(data)
    return Client(device_info)


def cmd_send(files: List[str]):
    """发送文件到所有 Kindle 设备."""
    client = _load_client()

    # 过滤支持的格式
    SUPPORTED = {'.pdf', '.epub', '.doc', '.docx', '.txt', '.rtf',
                 '.htm', '.html', '.png', '.gif', '.jpg', '.jpeg', '.bmp'}
    valid = [Path(f) for f in files if Path(f).suffix.lower() in SUPPORTED]
    skipped = [Path(f) for f in files if Path(f).suffix.lower() not in SUPPORTED]

    if skipped:
        print(f"⚠️  跳过不支持的文件: {', '.join(p.name for p in skipped)}")

    if not valid:
        print("❌ 没有可发送的文件")
        sys.exit(1)

    # 获取设备
    print("📡 获取 Kindle 设备列表...")
    devices = client.get_owned_devices()
    if not devices:
        print("❌ 没有找到 Kindle 设备")
        sys.exit(1)

    targets = [d.device_serial_number for d in devices]
    print(f"📱 目标设备: {', '.join(d.device_name for d in devices)}")

    # 逐个发送
    success = 0
    for fp in valid:
        if not fp.exists():
            print(f"❌ 文件不存在: {fp}")
            continue
        try:
            print(f"📤 发送: {fp.name}...", end=" ", flush=True)
            result = client.send_file(fp, targets, title=fp.stem)
            print(f"✅ (SKU: {result.sku})")
            success += 1
        except Exception as e:
            print(f"❌ {e}")

    # 总结
    total = len(valid)
    if success == total:
        print(f"\n✅ 全部完成 ({success}/{total})")
    else:
        print(f"\n⚠️  部分完成 ({success}/{total})")


def cmd_devices():
    """列出已注册的 Kindle 设备."""
    client = _load_client()
    devices = client.get_owned_devices()
    if not devices:
        print("没有找到 Kindle 设备")
        return
    print(f"找到 {len(devices)} 个设备:")
    for d in devices:
        print(f"  📱 {d.device_name}  (SN: {d.device_serial_number})")


def main():
    parser = argparse.ArgumentParser(description="Send to Kindle — CLI")
    sub = parser.add_subparsers(dest="command")

    send_p = sub.add_parser("send", help="发送文件到 Kindle")
    send_p.add_argument("files", nargs="+", help="文件路径")

    dev_p = sub.add_parser("devices", help="列出 Kindle 设备")

    args = parser.parse_args()
    if args.command == "send":
        cmd_send(args.files)
    elif args.command == "devices":
        cmd_devices()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
