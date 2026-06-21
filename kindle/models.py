"""Send to Kindle 数据模型."""

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field, fields
from typing import Any, List, Mapping, Optional


@dataclass(frozen=True)
class DeviceInfo:
    """Amazom 设备注册返回信息."""

    device_private_key: str = field(repr=False)
    adp_token: str = field(repr=False)
    device_type: str = ""
    given_name: str = ""
    name: str = ""
    account_pool: str = ""
    user_directed_id: str = ""
    user_device_name: str = ""
    home_region: Optional[str] = None

    @staticmethod
    def from_dict(d: Mapping[str, Any]) -> "DeviceInfo":
        fieldnames = {f.name for f in fields(DeviceInfo)}
        return DeviceInfo(**{k: v for k, v in d.items() if k in fieldnames})

    @staticmethod
    def from_xml(xml: bytes) -> "DeviceInfo":
        root = ET.fromstring(xml)
        info = {}
        for el in root:
            info[el.tag] = el.text or ""
        if "home_region" not in info:
            info["home_region"] = None
        return DeviceInfo.from_dict(info)

    def to_dict(self) -> dict:
        result = {}
        for f in fields(DeviceInfo):
            val = getattr(self, f.name)
            if val is not None:
                result[f.name] = val
        return result

    @staticmethod
    def from_json(d: dict) -> "DeviceInfo":
        return DeviceInfo.from_dict(d)


@dataclass(frozen=True)
class OwnedDevice:
    """用户的 Kindle 设备."""

    device_capabilities: Mapping[str, bool]
    device_name: str
    device_serial_number: str

    @staticmethod
    def from_dict(d: Mapping[str, Any]) -> "OwnedDevice":
        return OwnedDevice(
            device_capabilities=d.get("deviceCapabilities", {}),
            device_name=d.get("deviceName", "Unknown"),
            device_serial_number=d.get("deviceSerialNumber", ""),
        )


@dataclass(frozen=True)
class GetUploadUrlResponse:
    expiry_time: int
    status_code: int
    stk_token: str
    upload_url: str

    @staticmethod
    def from_dict(d: Mapping[str, Any]) -> "GetUploadUrlResponse":
        return GetUploadUrlResponse(
            expiry_time=d["expiryTime"],
            status_code=d["statusCode"],
            stk_token=d["stkToken"],
            upload_url=d["uploadUrl"],
        )


@dataclass(frozen=True)
class SendToKindleResponse:
    sku: str
    status_code: int

    @staticmethod
    def from_dict(d: Mapping[str, Any]) -> "SendToKindleResponse":
        return SendToKindleResponse(
            sku=d["sku"],
            status_code=d["statusCode"],
        )
