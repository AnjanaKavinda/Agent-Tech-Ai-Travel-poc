import httpx
import logging
import asyncio
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

class InternalHttpClient:
    def __init__(
        self,
        base_url: str,
        timeout: float = 10.0,
        max_retries: int = 3,
        backoff_factor: float = 0.5,
    ):
        self.client = httpx.AsyncClient(base_url=base_url, timeout=timeout)
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor

    async def _request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Any:
        attempt = 0

        while attempt <= self.max_retries:
            try:
                if method == "GET":
                    response = await self.client.get(path, params=params, headers=headers)
                elif method == "POST":
                    response = await self.client.post(path, json=json, headers=headers)
                elif method == "PUT":
                    response = await self.client.put(path, json=json, headers=headers)
                else:
                    raise ValueError(f"Unsupported HTTP method: {method}")

                response.raise_for_status()
                return response.json()

            except httpx.HTTPStatusError as e:
                status = e.response.status_code
                text = e.response.text
                logger.error(f"HTTP {method} error {status} for {path}: {text}")

                if status in {429} or 500 <= status < 600:
                    if attempt < self.max_retries:
                        delay = self.backoff_factor * (2 ** attempt)
                        logger.info(f"Retrying {method} {path} in {delay:.1f}s (attempt {attempt + 1})")
                        await asyncio.sleep(delay)
                        attempt += 1
                        continue
                raise

            except httpx.RequestError as e:
                logger.error(f"Request error on {method} {path}: {e}")
                if attempt < self.max_retries:
                    delay = self.backoff_factor * (2 ** attempt)
                    logger.info(f"Retrying {method} {path} in {delay:.1f}s (attempt {attempt + 1})")
                    await asyncio.sleep(delay)
                    attempt += 1
                    continue
                raise

            except Exception as e:
                logger.error(f"Unexpected error on {method} {path}: {e}")
                raise

        raise Exception(f"Max retries exceeded for {method} {path}")

    async def get(
        self,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Any:
        return await self._request("GET", path, params=params, headers=headers)

    async def post(
        self,
        path: str,
        json: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Any:
        return await self._request("POST", path, json=json, headers=headers)

    async def put(
        self,
        path: str,
        json: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Any:
        return await self._request("PUT", path, json=json, headers=headers)

    async def close(self):
        await self.client.aclose()



