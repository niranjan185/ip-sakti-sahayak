"""Security audit logging and sensitive data masking."""

import logging
from typing import Any, Dict, Optional

logger = logging.getLogger("backend.security")

SENSITIVE_KEYS = {
    "password",
    "password_hash",
    "hashed_password",
    "token",
    "access_token",
    "refresh_token",
    "authorization",
    "secret",
    "jwt_secret_key",
}


def mask_sensitive_value(key: str, value: Any) -> Any:
    """Mask credentials, tokens, or hashes to prevent leaking secrets in logs."""
    if not isinstance(value, str):
        return value

    key_lower = key.lower()
    if any(k in key_lower for k in SENSITIVE_KEYS):
        if len(value) <= 8:
            return "***REDACTED***"
        # Preserve first 3 and last 3 chars for debug correlation without exposing the secret
        return f"{value[:3]}...{value[-3:]} (redacted)"
    return value


def sanitize_audit_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Recursively sanitize dictionary to ensure no sensitive fields are logged in plaintext."""
    sanitized: Dict[str, Any] = {}
    for k, v in data.items():
        if isinstance(v, dict):
            sanitized[k] = sanitize_audit_data(v)
        elif isinstance(v, list):
            sanitized[k] = [
                sanitize_audit_data(item) if isinstance(item, dict) else mask_sensitive_value(k, item)
                for item in v
            ]
        else:
            sanitized[k] = mask_sensitive_value(k, v)
    return sanitized


def log_security_event(
    event_type: str,
    client_ip: str,
    principal_id: Optional[str] = None,
    path: Optional[str] = None,
    status_code: Optional[int] = None,
    detail: Optional[str] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> None:
    """Log a structured security audit event."""
    audit_record: Dict[str, Any] = {
        "event_type": event_type,
        "client_ip": client_ip,
        "principal_id": principal_id or "anonymous",
        "path": path or "unknown",
        "status_code": status_code,
        "detail": detail,
    }
    if extra:
        audit_record["extra"] = sanitize_audit_data(extra)

    logger.warning("SECURITY_AUDIT: %s", audit_record)

