"""Send to Kindle API 封装.

三步上传流程:
1. POST /GetUploadUrl  — 获取预签名上传 URL
2. PUT <upload_url>   — 上传文件内容
3. POST /SendToKindle — 触发发送到 Kindle 设备
"""

import json
import os
import time
from pathlib import Path
from typing import IO, Any, Dict, List, Mapping, Optional

import requests

from kindle.auth import OAuth2
from kindle.models import (
    DeviceInfo,
    GetUploadUrlResponse,
    OwnedDevice,
    SendToKindleResponse,
)
from kindle.signer import Signer

STK_SERVICE = "https://stkservice.amazon.com"
DEFAULT_CLIENT_INFO = {
    "appName": "ShellExtension",
    "appVersion": "1.1.1.253",
    "os": "MacOSX_10.14.6_x64",
    "osArchitecture": "x64",
}

# 支持的文档格式
SUPPORTED_FORMATS = {
    ".pdf": "application/pdf",
    ".epub": "application/epub+zip",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".rtf": "application/rtf",
    ".htm": "text/html",
    ".html": "text/html",
    ".png": "image/png",
    ".gif": "image/gif",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".bmp": "image/bmp",
}


class Client:
    """Send to Kindle 客户端."""

    def __init__(self, device_info: DeviceInfo):
        self._device_info = device_info
        self._signer = Signer.from_device_info(device_info)
        self._session = requests.Session()
        self._session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
            "Accept-Language": "en-US,*",
        })

    @property
    def device_info(self) -> DeviceInfo:
        return self._device_info

    # ── 设备管理 ──

    def get_owned_devices(self) -> List[OwnedDevice]:
        """获取用户的 Kindle 设备列表."""
        response = self._request("/GetListOfOwnedDevices", {})
        devices = response.get("ownedDevices", [])
        return [OwnedDevice.from_dict(d) for d in devices]

    # ── 发送流程 ──

    def send_file(
        self,
        file_path: Path,
        target_devices: List[str],
        *,
        title: Optional[str] = None,
        author: Optional[str] = None,
        archive: bool = True,
        on_progress: Optional[callable] = None,
    ) -> SendToKindleResponse:
        """发送文件到 Kindle 设备.

        Args:
            file_path: 文件路径
            target_devices: 目标设备 serial number 列表
            title: 文档标题 (默认取文件名)
            author: 文档作者
            archive: 是否同时添加到云端图书馆
            on_progress: 进度回调 (stage: str, percent: float)

        Returns:
            SendToKindleResponse
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        file_size = file_path.stat().st_size
        if file_size > 200 * 1024 * 1024:
            raise ValueError("文件超过 200MB 限制")

        suffix = file_path.suffix.lower()
        if suffix not in SUPPORTED_FORMATS:
            raise ValueError(f"不支持的文件格式: {suffix}，支持: {', '.join(SUPPORTED_FORMATS)}")

        fmt = suffix.lstrip(".")
        author = author or "Unknown"
        title = title or file_path.stem

        if on_progress:
            on_progress("获取上传地址...", 0.1)

        # Step 1: GetUploadUrl
        upload_resp = self._get_upload_url(file_size)
        stk_token = upload_resp["stkToken"]
        upload_url = upload_resp["uploadUrl"]

        if on_progress:
            on_progress("上传文件中...", 0.2)

        # Step 2: PUT file
        self._upload_file(upload_url, file_path, on_progress)

        if on_progress:
            on_progress("提交发送请求...", 0.9)

        # Step 3: SendToKindle
        result = self._send_to_kindle(
            stk_token=stk_token,
            target_device_serial_numbers=target_devices,
            author=author,
            title=title,
            format=fmt,
            archive=archive,
        )

        return result

    def send_files(
        self,
        file_paths: List[Path],
        target_devices: List[str],
        *,
        author: Optional[str] = None,
        on_progress: Optional[callable] = None,
    ) -> list:
        """批量发送文件."""
        results = []
        total = len(file_paths)
        for i, fp in enumerate(file_paths):
            if on_progress:
                on_progress(f"[{i + 1}/{total}] {fp.name}", 0)
            result = self.send_file(
                fp, target_devices,
                author=author,
                title=fp.stem,
                on_progress=lambda stage, pct: None,
            )
            results.append({"file": fp.name, "result": result})
        return results

    def logout(self) -> None:
        """注销设备."""
        path = "/FirsProxy/disownFiona?contentDeleted=false"
        digest = self._signer.digest_header_for_request("GET", path, "")
        headers = {
            "Content-Type": "text/xml",
            "X-ADP-Request-Digest": digest,
            "X-ADP-Authentication-Token": self._signer.adp_token,
            "Accept-Language": "en-US,*",
        }
        resp = self._session.get(f"https://firs-ta-g7g.amazon.com{path}", headers=headers)
        resp.raise_for_status()

    # ── 持久化 ──

    def save(self, path: str) -> None:
        """保存客户端凭证到 JSON 文件."""
        data = self._device_info.to_dict()
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w") as f:
            json.dump(data, f, indent=2)

    @classmethod
    def load(cls, path: str) -> "Client":
        """从 JSON 文件加载客户端凭证."""
        with open(path) as f:
            data = json.load(f)
        return cls(DeviceInfo.from_json(data))

    @staticmethod
    def create(device_name: str = "KindleSend") -> "Client":
        """完整认证流程 (CLI 使用)."""
        auth = OAuth2()
        signin_url = auth.get_signin_url()
        print("请在浏览器中打开此链接并登录 Amazon 账号:")
        print(signin_url)
        redirect_url = input("\n登录完成后，复制浏览器地址栏的完整 URL 粘贴到这里:\n> ").strip()
        device_info = auth.create_client(redirect_url, device_name)
        return Client(device_info)

    # ── 内部 API 调用 ──

    def _get_upload_url(self, file_size: int) -> dict:
        return self._request("/GetUploadUrl", {"fileSize": file_size})

    def _upload_file(
        self,
        url: str,
        file_path: Path,
        on_progress: Optional[callable] = None,
    ) -> None:
        """通过 HTTP PUT 上传文件 (使用 Content-Length, 非 chunked)."""
        file_size = file_path.stat().st_size

        if on_progress:
            on_progress("上传文件中...", 0.3)

        class ProgressFile:
            """文件包装器,在 read 时报告进度."""
            def __init__(self, fp, size):
                self._fp = fp
                self._size = size
                self._read = 0

            def read(self, n=-1):
                chunk = self._fp.read(n)
                if chunk:
                    self._read += len(chunk)
                    if on_progress:
                        pct = 0.3 + (self._read / self._size) * 0.55
                        on_progress(f"上传中... {self._read / 1024 / 1024:.1f}MB", pct)
                return chunk

            def __getattr__(self, name):
                return getattr(self._fp, name)

        with open(file_path, "rb") as fp:
            resp = self._session.put(
                url,
                data=ProgressFile(fp, file_size),
                headers={
                    "Content-Length": str(file_size),
                    "Accept-Encoding": "gzip, deflate",
                },
            )
            resp.raise_for_status()

    def _send_to_kindle(
        self,
        stk_token: str,
        target_device_serial_numbers: List[str],
        author: str,
        title: str,
        format: str,
        archive: bool = True,
    ) -> SendToKindleResponse:
        body = {
            "DocumentMetadata": {
                "author": author,
                "crc32": 0,
                "inputFormat": format,
                "title": title,
            },
            "archive": archive,
            "deliveryMechanism": "WIFI",
            "outputFormat": "MOBI",
            "stkToken": stk_token,
            "targetDevices": target_device_serial_numbers,
        }
        response = self._request("/SendToKindle", body)
        return SendToKindleResponse.from_dict(response)

    def _request(self, path: str, body: Mapping[str, Any]) -> Mapping[str, Any]:
        """发送签名请求到 STK 服务."""
        data = json.dumps(
            {"ClientInfo": DEFAULT_CLIENT_INFO, **body},
            indent=4,
        )
        digest = self._signer.digest_header_for_request("POST", path, data)

        headers = {
            "Accept": "application/json",
            "Accept-Encoding": "gzip, deflate",
            "Content-Type": "application/json",
            "X-ADP-Request-Digest": digest,
            "X-ADP-Authentication-Token": self._signer.adp_token,
        }

        resp = self._session.post(
            f"{STK_SERVICE}{path}",
            data=data,
            headers=headers,
            timeout=60,
        )
        if resp.status_code != 200:
            raise RuntimeError(
                f"API 请求失败 [{resp.status_code}] {path}: {resp.text[:500]}"
            )
        return resp.json()
