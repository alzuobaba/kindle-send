"""后台工作线程 —— 在 QThread 中执行网络操作."""

import traceback
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import QThread, Signal

from kindle.api import Client
from kindle.auth import OAuth2
from kindle.models import DeviceInfo, OwnedDevice, SendToKindleResponse


class LoginWorker(QThread):
    """后台执行 OAuth2 认证 + 设备注册."""

    finished = Signal(object)   # DeviceInfo
    error = Signal(str)

    def __init__(self, oauth2: OAuth2, redirect_url: str, device_name: str = "KindleSend"):
        super().__init__()
        self._oauth2 = oauth2
        self._redirect_url = redirect_url
        self._device_name = device_name

    def run(self):
        try:
            device_info = self._oauth2.create_client(self._redirect_url, self._device_name)
            self.finished.emit(device_info)
        except Exception as e:
            self.error.emit(f"登录失败: {e}\n{traceback.format_exc()}")


class DevicesWorker(QThread):
    """后台获取设备列表."""

    finished = Signal(list)    # List[OwnedDevice]
    error = Signal(str)

    def __init__(self, client: Client):
        super().__init__()
        self.client = client

    def run(self):
        try:
            devices = self.client.get_owned_devices()
            self.finished.emit(devices)
        except Exception as e:
            self.error.emit(str(e))


class SendWorker(QThread):
    """后台执行文件发送."""

    progress = Signal(str, float)   # (message, percent 0.0~1.0)
    file_progress = Signal(str, float)  # (file_name, file_percent)
    item_finished = Signal(str, str)  # (file_name, "success"|"error|detail")
    all_finished = Signal(list)      # List[dict] results
    error = Signal(str)

    def __init__(self, client: Client, files: List[Path], target_devices: List[str],
                 author: str = "", archive: bool = True):
        super().__init__()
        self.client = client
        self.files = files
        self.target_devices = target_devices
        self.author = author
        self.archive = archive

    def run(self):
        results = []
        total = len(self.files)

        for i, fp in enumerate(self.files):
            self.file_progress.emit(fp.name, (i / total))

            try:
                title = fp.stem
                local_progress = [0.0]

                def on_progress(stage: str, pct: float):
                    self.progress.emit(f"[{i + 1}/{total}] {fp.name}: {stage}", pct)
                    local_progress[0] = pct

                result = self.client.send_file(
                    fp, self.target_devices,
                    title=title,
                    author=self.author,
                    archive=self.archive,
                    on_progress=on_progress,
                )
                results.append({
                    "file": fp.name,
                    "status": "success",
                    "sku": result.sku,
                })
                self.item_finished.emit(fp.name, "success")

            except Exception as e:
                err_msg = str(e)
                results.append({
                    "file": fp.name,
                    "status": "error",
                    "error": err_msg,
                })
                self.item_finished.emit(fp.name, f"error: {err_msg}")

            self.file_progress.emit(fp.name, (i + 1) / total)

        self.all_finished.emit(results)


class LogoutWorker(QThread):
    """后台注销设备."""

    finished = Signal()
    error = Signal(str)

    def __init__(self, client: Client):
        super().__init__()
        self.client = client

    def run(self):
        try:
            self.client.logout()
            self.finished.emit()
        except Exception as e:
            self.error.emit(str(e))
