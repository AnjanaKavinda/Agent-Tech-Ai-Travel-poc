# shared/clients/http_client.py
from __future__ import annotations
import asyncio, time
from typing import Any, Dict, Optional
import httpx

DEFAULT_TIMEOUT = httpx.Timeout(10.0, connect=3.0)
MAX_RETRIES = 2
INITIAL_BACKOFF = 0.25
CB_OPEN_SECS = 30

class ServiceError(RuntimeError): ...
class CircuitOpenError(ServiceError): ...
class UpstreamTimeout(ServiceError): ...
class UpstreamHTTPError(ServiceError):
    def __init__(self, status: int, body: Any):
        super().__init__(f"upstream status={status}")
        self.status = status
        self.body = body

class ServiceClient:
    def __init__(
        self,
        base_url: str,
        default_headers: Optional[Dict[str, str]] = None,
        timeout: httpx.Timeout = DEFAULT_TIMEOUT,
        max_retries: int = MAX_RETRIES,
    ):
        self.base_url = base_url.rstrip("/")
        self.headers = default_headers or {}
        self.timeout = timeout
        self.max_retries = max_retries
        self._cb_open_until = 0.0

    def _check_circuit(self):
        if time.time() < self._cb_open_until:
            raise CircuitOpenError("circuit_open")

    def _trip_circuit(self):
        self._cb_open_until = time.time() + CB_OPEN_SECS

    async def _send(self, method: str, path: str, *, json: Any = None,
                    params: Dict[str, Any] | None = None,
                    extra_headers: Dict[str, str] | None = None,
                    timeout: httpx.Timeout | float | None = None) -> httpx.Response:
        self._check_circuit()
        url = f"{self.base_url}/{path.lstrip('/')}"
        last_exc: Optional[Exception] = None
        headers = dict(self.headers)
        if extra_headers:
            headers.update(extra_headers)
        req_timeout = timeout if timeout is not None else self.timeout

        for attempt in range(self.max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=req_timeout) as cli:
                    resp = await cli.request(method, url, json=json, params=params, headers=headers)
                    if 200 <= resp.status_code < 300:
                        return resp
                    if resp.status_code in (408, 429) or (500 <= resp.status_code < 600):
                        last_exc = UpstreamHTTPError(resp.status_code, await _safe_json(resp))
                    else:
                        raise UpstreamHTTPError(resp.status_code, await _safe_json(resp))
            except (httpx.ConnectError, httpx.ReadTimeout, httpx.WriteError) as e:
                last_exc = UpstreamTimeout(str(e))
            await asyncio.sleep(INITIAL_BACKOFF * (2 ** attempt))

        self._trip_circuit()
        if last_exc:
            raise last_exc
        raise ServiceError("unknown_upstream_error")

    async def get_json(self, path: str, *, params: Dict[str, Any] | None = None,
                       extra_headers: Dict[str, str] | None = None,
                       timeout: httpx.Timeout | float | None = None) -> Any:
        r = await self._send("GET", path, params=params, extra_headers=extra_headers, timeout=timeout)
        return await _safe_json(r)

    async def post_json(self, path: str, *, json: Any = None,
                        extra_headers: Dict[str, str] | None = None,
                        timeout: httpx.Timeout | float | None = None) -> Any:
        r = await self._send("POST", path, json=json, extra_headers=extra_headers, timeout=timeout)
        return await _safe_json(r)

async def _safe_json(resp: httpx.Response) -> Any:
    try:
        return resp.json()
    except Exception:
        return {"text": resp.text}
