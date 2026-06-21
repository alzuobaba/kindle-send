"""Send to Kindle — 逆向工程核心协议库.

基于 stkclient (MIT License) 和 kindlecli (MIT License) 的研究成果.
"""

from kindle.api import Client
from kindle.auth import OAuth2
from kindle.models import DeviceInfo, OwnedDevice

__all__ = ["Client", "OAuth2", "DeviceInfo", "OwnedDevice"]
