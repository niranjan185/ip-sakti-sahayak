"""Server-Side Request Forgery (SSRF) validator for external Bhashini endpoints.

Strictly protects against malicious callback URLs, internal network probing,
private IP redirects, and non-HTTPS endpoints returned by untrusted provider configurations.
"""

import ipaddress
import logging
from typing import List, Optional
from urllib.parse import urlparse

from backend.app.core.config import get_settings
from backend.app.services.speech.exceptions import ProviderInferenceError

logger = logging.getLogger(__name__)


class SSRFValidationError(ProviderInferenceError):
    """Raised when an external endpoint violates SSRF isolation policy."""

    def __init__(self, detail: str):
        super().__init__(provider_id="bhashini", detail=f"SSRF Protection Rejected Endpoint: {detail}")


class BhashiniSSRFValidator:
    """Validates URLs against strict allowlists, schemes, ports, and IP isolation."""

    DEFAULT_ALLOWED_HOSTS = [
        "meity-auth.ulcacontrib.org",
        "dhruva-api.bhashini.gov.in",
        "bhashini.gov.in",
        "ulcacontrib.org",
    ]

    def __init__(self, allowed_hosts: Optional[List[str]] = None):
        settings = get_settings()
        self.allowed_hosts = allowed_hosts or getattr(
            settings, "BHASHINI_ALLOWED_HOSTS", self.DEFAULT_ALLOWED_HOSTS
        )

    def validate_url(self, url: str, purpose: str = "endpoint") -> str:
        """Validate URL to ensure it is safe from SSRF and targeting trusted Bhashini infrastructure.

        Args:
            url: The URL to validate.
            purpose: Human-readable purpose string for error reporting.

        Returns:
            The validated canonical URL string.

        Raises:
            SSRFValidationError: If any safety constraint is violated.
        """
        if not url or not isinstance(url, str):
            raise SSRFValidationError(f"Invalid {purpose} URL: URL cannot be empty.")

        try:
            parsed = urlparse(url.strip())
        except Exception as exc:
            raise SSRFValidationError(f"Failed to parse {purpose} URL: {exc}")

        # 1. Mandatory HTTPS Scheme
        if parsed.scheme.lower() != "https":
            raise SSRFValidationError(
                f"Insecure scheme '{parsed.scheme}' rejected for {purpose}. Only HTTPS is permitted."
            )

        # 2. Hostname presence
        hostname = (parsed.hostname or "").lower().strip()
        if not hostname:
            raise SSRFValidationError(f"Missing hostname in {purpose} URL '{url}'.")

        # 3. Reject local / loopback hostnames
        if hostname in ("localhost", "localhost.localdomain", "broadcasthost") or hostname.endswith(".local") or hostname.endswith(".internal"):
            raise SSRFValidationError(
                f"Loopback/local hostname '{hostname}' is strictly prohibited for {purpose}."
            )

        # 4. Reject IP addresses directly (literal IPv4 or IPv6)
        try:
            ip_obj = ipaddress.ip_address(hostname)
            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_multicast or ip_obj.is_reserved:
                raise SSRFValidationError(
                    f"Private/Reserved IP target '{hostname}' is strictly prohibited for {purpose}."
                )
            # Even public IP literals are rejected: Bhashini requires valid hostnames matching certificates
            raise SSRFValidationError(
                f"Direct IP address '{hostname}' is prohibited for {purpose}; hostname required."
            )
        except ValueError:
            # Not an IP address string, which is expected for proper domain names
            pass

        # 5. Restrict port to standard HTTPS port (443) or unspecified
        if parsed.port is not None and parsed.port != 443:
            raise SSRFValidationError(
                f"Non-standard port '{parsed.port}' is prohibited for {purpose}. Only standard port 443 allowed."
            )

        # 6. Validate against allowed hostnames
        if not self._is_host_allowed(hostname):
            raise SSRFValidationError(
                f"Host '{hostname}' is not in the approved Bhashini host allowlist: {', '.join(sorted(self.allowed_hosts))}."
            )

        return url.strip()

    def _is_host_allowed(self, hostname: str) -> bool:
        """Check if hostname matches exact allowed host or is an allowed subdomain."""
        for allowed in self.allowed_hosts:
            allowed_clean = allowed.lower().strip()
            if hostname == allowed_clean or hostname.endswith(f".{allowed_clean}"):
                return True
        return False
