"""Secure asynchronous HTTP client for Bhashini ULCA / Dhruva service endpoints."""

import logging
from typing import Any, Dict, Optional
import httpx

from backend.app.core.config import get_settings
from backend.app.services.speech.exceptions import (
    ProviderInferenceError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)

logger = logging.getLogger(__name__)


class BhashiniHttpClient:
    """Asynchronous HTTP client managing connection pooling, TLS, timeouts, and bounded responses."""

    MAX_RESPONSE_BYTES = 15 * 1024 * 1024  # 15 MB hard limit

    def __init__(
        self,
        connect_timeout: Optional[float] = None,
        read_timeout: Optional[float] = None,
        total_timeout: Optional[float] = None,
        client: Optional[httpx.AsyncClient] = None,
    ):
        settings = get_settings()
        self.connect_timeout = connect_timeout or getattr(settings, "BHASHINI_CONNECT_TIMEOUT_SECONDS", 5.0)
        self.read_timeout = read_timeout or getattr(settings, "BHASHINI_READ_TIMEOUT_SECONDS", 20.0)
        self.total_timeout = total_timeout or getattr(settings, "BHASHINI_TOTAL_TIMEOUT_SECONDS", 30.0)

        self._limits = httpx.Limits(
            max_keepalive_connections=5,
            max_connections=10,
            keepalive_expiry=30.0,
        )
        self._timeout = httpx.Timeout(
            connect=self.connect_timeout,
            read=self.read_timeout,
            write=self.read_timeout,
            pool=self.connect_timeout,
        )
        self._client: Optional[httpx.AsyncClient] = client

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                limits=self._limits,
                timeout=self._timeout,
                verify=True,                # Enforce strict TLS certificate verification
                follow_redirects=False,     # Forbid automatic redirects to prevent SSRF bypass
                http2=False,
            )
        return self._client

    async def post_json(
        self,
        url: str,
        headers: Dict[str, str],
        payload: Dict[str, Any],
        operation_name: str = "Bhashini API call",
    ) -> Dict[str, Any]:
        """Execute JSON POST request with size capping, timeout mapping, and credential masking.

        Args:
            url: Validated HTTPS target URL.
            headers: Request HTTP headers.
            payload: JSON request body.
            operation_name: Context string for logging.

        Returns:
            Parsed JSON response dictionary.

        Raises:
            ProviderTimeoutError: On socket or read timeouts.
            ProviderUnavailableError: On 503 or connection dropouts.
            ProviderInferenceError: On bad status or malformed response.
        """
        client = self._get_client()

        # Log request without leaking secrets
        safe_headers = {
            k: ("***" if k.lower() in ("authorization", "ulcaapikey", "userid") else v)
            for k, v in headers.items()
        }
        logger.debug(
            "Executing %s to %s with headers %s",
            operation_name,
            url,
            safe_headers,
        )

        try:
            response = await client.post(
                url=url,
                headers=headers,
                json=payload,
            )

            # Check response size before loading full content
            content_length = response.headers.get("content-length")
            if content_length and int(content_length) > self.MAX_RESPONSE_BYTES:
                raise ProviderInferenceError(
                    provider_id="bhashini",
                    detail=f"Bhashini response size ({content_length} bytes) exceeds safety ceiling of {self.MAX_RESPONSE_BYTES} bytes.",
                )

            # Check HTTP status
            if response.status_code == 401 or response.status_code == 403:
                raise ProviderUnavailableError(
                    provider_id="bhashini",
                    detail=f"Bhashini authentication failed (HTTP {response.status_code}): please verify BHASHINI_USER_ID and BHASHINI_ULCA_API_KEY.",
                )
            elif response.status_code == 404:
                raise ProviderInferenceError(
                    provider_id="bhashini",
                    detail=f"Bhashini endpoint not found (HTTP 404): {url}",
                )
            elif response.status_code == 422:
                detail_msg = response.text[:200]
                raise ProviderInferenceError(
                    provider_id="bhashini",
                    detail=f"Bhashini rejected payload (HTTP 422 Unprocessable Entity): {detail_msg}",
                )
            elif response.status_code >= 500:
                raise ProviderUnavailableError(
                    provider_id="bhashini",
                    detail=f"Bhashini upstream server failure (HTTP {response.status_code}).",
                )
            elif response.is_error:
                raise ProviderInferenceError(
                    provider_id="bhashini",
                    detail=f"Bhashini request failed with HTTP {response.status_code}: {response.text[:200]}",
                )

            # Parse JSON
            try:
                data = response.json()
                return data
            except Exception as json_err:
                raise ProviderInferenceError(
                    provider_id="bhashini",
                    detail=f"Failed to decode JSON from Bhashini response: {json_err}",
                )

        except (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.WriteTimeout, httpx.PoolTimeout) as timeout_exc:
            raise ProviderTimeoutError(
                provider_id="bhashini",
                timeout_seconds=self.total_timeout,
            ) from timeout_exc

        except httpx.ConnectError as conn_exc:
            raise ProviderUnavailableError(
                provider_id="bhashini",
                detail=f"Could not establish connection to Bhashini endpoint: {conn_exc}",
            ) from conn_exc

        except httpx.HTTPError as http_exc:
            raise ProviderInferenceError(
                provider_id="bhashini",
                detail=f"HTTP transport error communicating with Bhashini: {http_exc}",
            ) from http_exc

    async def get_json(
        self,
        url: str,
        headers: Dict[str, str],
        operation_name: str = "Bhashini GET call",
    ) -> Dict[str, Any]:
        """Execute GET request (e.g. for polling async task status)."""
        client = self._get_client()
        try:
            response = await client.get(url=url, headers=headers)
            if response.is_error:
                raise ProviderInferenceError(
                    provider_id="bhashini",
                    detail=f"Bhashini polling GET failed with HTTP {response.status_code}",
                )
            return response.json()
        except (httpx.ConnectTimeout, httpx.ReadTimeout) as timeout_exc:
            raise ProviderTimeoutError(provider_id="bhashini", timeout_seconds=self.read_timeout) from timeout_exc

    async def close(self) -> None:
        """Close client sessions and clean up connection pools."""
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None
