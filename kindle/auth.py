"""OAuth2 PKCE 认证流程 — 用于 Amazon Send to Kindle.

流程:
1. 生成 code_verifier → code_challenge (S256)
2. 构造 Amazon 登录 URL, 用户在浏览器完成认证
3. Amazon 重定向到 amazon.com/gp/sendtokindle?authorization_code=xxx
4. 用户复制完整的重定向 URL 粘贴回本程序
5. 交换授权码获取 access_token
6. 注册虚拟设备获取长期有效的 DeviceInfo (含 RSA 私钥)
"""

import base64
import hashlib
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional
from urllib.parse import parse_qs, urlparse

from kindle.models import DeviceInfo

CLIENT_ID = "658490dfb190e494030082836775981fa23be0c2425441860352ba0f55915b43002d"

SIGNIN_URL = "https://www.amazon.com/ap/signin"
TOKEN_URL = "https://api.amazon.com/auth/token"
REGISTER_URL = "https://firs-ta-g7g.amazon.com/FirsProxy/registerDeviceWithToken"


class OAuth2:
    """OAuth2 PKCE 认证处理器."""

    def __init__(self):
        self._verifier = self._generate_code_verifier()

    def get_signin_url(self) -> str:
        """构造 Amazon 登录 URL，用户需要在浏览器中打开并完成认证."""
        challenge = self._code_challenge(self._verifier)

        params = {
            "openid.claimed_id": "http://specs.openid.net/auth/2.0/identifier_select",
            "openid.ns.oa2": "http://www.amazon.com/ap/ext/oauth/2",
            "openid.ns": "http://specs.openid.net/auth/2.0",
            "openid.identity": "http://specs.openid.net/auth/2.0/identifier_select",
            "openid.oa2.client_id": f"device:{CLIENT_ID}",
            "openid.mode": "checkid_setup",
            "openid.oa2.scope": "device_auth_access",
            "openid.oa2.response_type": "code",
            "openid.oa2.code_challenge": challenge,
            "openid.oa2.code_challenge_method": "S256",
            "openid.return_to": "https://www.amazon.com/gp/sendtokindle",
            "openid.ns.pape": "http://specs.openid.net/extensions/pape/1.0",
            "openid.pape.max_auth_age": "0",
            "accountStatusPolicy": "P1",
            "openid.assoc_handle": "amzn_device_na",
            "pageId": "amzn_device_common_dark",
            "disableLoginPrepopulate": "1",
        }

        query = "&".join(f"{k}={urllib.parse.quote(v, safe='')}" for k, v in params.items())
        return f"{SIGNIN_URL}?{query}"

    def create_client(self, redirect_url: str, device_name: str = "KindleSend") -> DeviceInfo:
        """用重定向 URL 中的授权码完成认证并注册设备.

        Args:
            redirect_url: 用户完成 Amazon 登录后重定向到的完整 URL
            device_name: 注册的设备名

        Returns:
            DeviceInfo 包含 RSA 私钥和 ADP token
        """
        code = self._parse_authorization_code(redirect_url)
        access_token = self._token_exchange(code, self._verifier)
        device_info = self._register_device(access_token, device_name)
        return device_info

    # --- 内部方法 ---

    @staticmethod
    def _generate_code_verifier() -> str:
        """生成 32 字节随机数，base64url 编码."""
        random_bytes = os.urandom(32)
        return base64.urlsafe_b64encode(random_bytes).rstrip(b"=").decode("ascii")

    @staticmethod
    def _code_challenge(verifier: str) -> str:
        """S256: SHA-256(code_verifier) → base64url."""
        digest = hashlib.sha256(verifier.encode("ascii")).digest()
        return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")

    @staticmethod
    def _parse_authorization_code(redirect_url: str) -> str:
        """从重定向 URL 中提取 authorization_code. """
        parsed = urlparse(redirect_url)
        params = parse_qs(parsed.query)
        codes = params.get("openid.oa2.authorization_code")
        if not codes:
            # 也尝试从 fragment 中提取
            if parsed.fragment:
                fragment_params = parse_qs(parsed.fragment)
                codes = fragment_params.get("openid.oa2.authorization_code")
        if not codes:
            raise ValueError("无法从重定向 URL 中找到授权码:\n"
                             f"{redirect_url}\n\n"
                             "请确保复制了完整的 URL (包含 ?openid.oa2.authorization_code=...)")
        return codes[0]

    @staticmethod
    def _token_exchange(authorization_code: str, code_verifier: str) -> str:
        """交换授权码获取 access_token."""
        body = json.dumps({
            "app_name": "Unknown",
            "client_domain": "DeviceLegacy",
            "client_id": CLIENT_ID,
            "code_algorithm": "SHA-256",
            "code_verifier": code_verifier,
            "requested_token_type": "access_token",
            "source_token": authorization_code,
            "source_token_type": "authorization_code",
        }).encode("utf-8")

        req = urllib.request.Request(
            url=TOKEN_URL,
            data=body,
            headers={
                "Accept-Language": "en-US",
                "x-amzn-identity-auth-domain": "api.amazon.com",
                "Content-Type": "application/json",
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req) as r:
                res = json.load(r)
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")
            raise RuntimeError(f"Token exchange 失败 ({e.code}): {msg}") from e

        return str(res["access_token"])

    @staticmethod
    def _register_device(access_token: str, device_name: str = "KindleSend") -> DeviceInfo:
        """注册虚拟设备，获取长期有效的 RSA 密钥和 ADP token."""
        xml_body = (
            "<?xml version='1.0' encoding='UTF-8'?>"
            "<request><parameters>"
            f"<deviceType>A1K6D1WRW0MALS</deviceType>"
            f"<deviceSerialNumber>ZYSQ37GQ5JQDAIKDZ3WYH6I74MJCVEGG</deviceSerialNumber>"
            f"<pid>D21NN3GG</pid>"
            f"<authToken>{access_token}</authToken>"
            f"<authTokenType>AccessToken</authTokenType>"
            f"<softwareVersion>253</softwareVersion>"
            f"<os_version>MacOSX_10.14.6_x64</os_version>"
            f"<device_model>{device_name}</device_model>"
            "</parameters></request>"
        )

        req = urllib.request.Request(
            url=REGISTER_URL,
            data=xml_body.encode("utf-8"),
            headers={
                "Content-Type": "text/xml",
                "Expect": "",
                "Accept-Language": "en-US,*",
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req) as r:
                return DeviceInfo.from_xml(r.read())
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")
            raise RuntimeError(f"设备注册失败 ({e.code}): {msg}") from e
