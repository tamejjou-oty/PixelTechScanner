"""
Input validation utilities for PixelTech Scanner.
"""

import re
from urllib.parse import urlparse
from typing import Optional, Tuple, Any


def validate_url(url: Optional[str]) -> Tuple[bool, str]:
    """Validates that a string is a well-formed HTTP/HTTPS URL."""
    if not url or not isinstance(url, str):
        return False, "URL cannot be empty."
    url_clean = url.strip()
    try:
        parsed = urlparse(url_clean)
        if not parsed.scheme or parsed.scheme not in ["http", "https"]:
            return False, "URL must start with http:// or https://"
        if not parsed.netloc:
            return False, "URL is missing a valid domain name."
        return True, ""
    except Exception as e:
        return False, f"Malformed URL: {e}"


def validate_price(price: Any) -> Tuple[bool, str]:
    """Validates that a price value is positive numeric."""
    if price is None:
        return False, "Price cannot be None."
    try:
        val = float(price)
        if val <= 0:
            return False, "Price must be strictly positive."
        return True, ""
    except (ValueError, TypeError):
        return False, "Price must be a valid number."


def normalize_sku(sku: Optional[str]) -> Optional[str]:
    """Normalizes an SKU string for comparison."""
    if not sku:
        return None
    cleaned = str(sku).strip().upper()
    return cleaned if cleaned else None
