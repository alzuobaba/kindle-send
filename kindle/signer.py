"""RSA 请求签名 — Amazon ADP 协议.

⚠️ 这是逆向工程得到的自定义签名方案，与标准 PKCS#1 v1.5 不同：
   - 不使用 DigestInfo 前缀
   - 使用特殊的 01+FFs+00 填充, 填充到正好 256 字节
   - SHA-256 摘要放在填充之后
"""

import base64
import datetime
import hashlib
from dataclasses import dataclass
from typing import Optional

import rsa
from rsa import core, transform

from kindle.models import DeviceInfo

# 原始 hex 从 stkclient 精确提取 (446 hex chars = 01 + ff*221 + 00 = 223 bytes)
_AMAZON_PADDING = bytes.fromhex(
    "01"
    "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff"
    "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff"
    "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff"
    "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff"
    "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff"
    "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff"
    "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff"
    "ffffffffffffffffffffff"
    "00"
)


@dataclass(frozen=True)
class Signer:
    """ADP 请求签名器."""

    device_private_key: rsa.PrivateKey
    adp_token: str

    @staticmethod
    def from_device_info(d: DeviceInfo) -> "Signer":
        k = rsa.PrivateKey.load_pkcs1(d.device_private_key.encode("utf-8"))
        return Signer(device_private_key=k, adp_token=d.adp_token)

    def digest_header_for_request(
        self,
        method: str,
        path: str,
        post_data: str,
        signing_date: Optional[str] = None,
    ) -> str:
        """计算 X-ADP-Request-Digest 头的值.

        格式: "base64_signature:ISO8601_date"

        Args:
            method: HTTP 方法 (GET/POST)
            path: URL 路径 (如 /GetUploadUrl)
            post_data: 请求体, 空串若没有
            signing_date: 签名日期, 默认当前 UTC 时间
        """
        if signing_date is None:
            signing_date = _get_signing_date()

        # 构造待签名字符串: method\npath\ndate\nbody\ntoken
        sig_data = "\n".join([method, path, signing_date, post_data, self.adp_token])
        digest = _sha256(sig_data.encode("utf-8"))

        # 自定义填充 + 摘要
        padded = _AMAZON_PADDING + digest

        # RSA 私钥加密 (签名)
        payload = transform.bytes2int(padded)
        encrypted = core.encrypt_int(payload, self.device_private_key.d, self.device_private_key.n)
        encrypted_bytes = transform.int2bytes(encrypted, 256)

        bytes64 = base64.b64encode(encrypted_bytes).decode("utf-8")
        return f"{bytes64}:{signing_date}"


def _get_signing_date() -> str:
    """返回 ISO8601 UTC 时间戳，格式: 2021-10-09T05:02:38Z"""
    return (
        datetime.datetime.now(datetime.timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _sha256(s: bytes) -> bytes:
    return hashlib.sha256(s).digest()
