import os
import httpx
from typing import Dict, Any

BASE = os.environ["MT5_CONNECTOR_URL"].rstrip("/")
TOKEN = os.environ.get("MT5_CONNECTOR_TOKEN", "")
HEADERS = {"X-Connector-Token": TOKEN} if TOKEN else {}

class ConnectorError(Exception):
    def __init__(self, code: str, message: str):
        self.code, self.message = code, message
        super().__init__(f"{code}: {message}")

def _post(path: str, payload: Dict[str, Any], timeout: float = 30.0) -> Dict[str, Any]:
    try:
        r = httpx.post(f"{BASE}{path}", json=payload, headers=HEADERS, timeout=timeout)
    except httpx.ConnectError:
        raise ConnectorError("CONNECTOR_UNREACHABLE", "MT5 connector is not reachable")
    except httpx.TimeoutException:
        raise ConnectorError("CONNECTOR_TIMEOUT", "MT5 connector timed out")
    if r.status_code == 401:
        raise ConnectorError("CONNECTOR_AUTH", "Connector token rejected")
    r.raise_for_status()
    return r.json()

def connect(login: int, password: str, server: str) -> Dict[str, Any]:
    body = _post("/connect", {"login": login, "password": password, "server": server})
    if not body["ok"]:
        raise ConnectorError(body["error_code"], body["error_message"])
    return body["account"]

def sync(login: int, password: str, server: str) -> Dict[str, Any]:
    body = _post("/sync", {"login": login, "password": password, "server": server}, timeout=120.0)
    if not body["ok"]:
        raise ConnectorError(body["error_code"], body["error_message"])
    return body
