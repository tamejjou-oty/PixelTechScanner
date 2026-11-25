"""
Centralized Logging and Error Management for PixelTech Scanner.
Provides sanitized logging with credential masking and unique operation IDs.
"""

import os
import re
import sys
import uuid
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime
from typing import Optional

# Path configurations
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGS_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOGS_DIR, exist_ok=True)
DEFAULT_LOG_FILE = os.path.join(LOGS_DIR, "pixeltech.log")

# Regex pattern for masking sensitive API keys and secrets
CREDENTIAL_PATTERNS = [
    re.compile(r"(cs_[a-zA-Z0-9]{20,})", re.IGNORECASE),
    re.compile(r"(ck_[a-zA-Z0-9]{20,})", re.IGNORECASE),
    re.compile(r'(["\']?(?:consumer_secret|consumer_key|secret|password|token)["\']?\s*[:=]\s*["\'])([^"\']+)(["\'])', re.IGNORECASE),
]


class CredentialMaskingFilter(logging.Filter):
    """Filter that sanitizes credentials before logs are emitted."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self.mask_secrets(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {k: self.mask_secrets(str(v)) if isinstance(v, str) else v for k, v in record.args.items()}
            elif isinstance(record.args, tuple):
                record.args = tuple(self.mask_secrets(str(arg)) if isinstance(arg, str) else arg for arg in record.args)
        return True

    @staticmethod
    def mask_secrets(text: str) -> str:
        if not text:
            return text
        result = text
        # Mask direct cs_ / ck_ tokens
        result = re.sub(r"cs_[a-zA-Z0-9]{20,}", "cs_********************", result)
        result = re.sub(r"ck_[a-zA-Z0-9]{20,}", "ck_********************", result)
        # Mask key-value patterns
        def replace_kv(match):
            prefix = match.group(1)
            suffix = match.group(3)
            return f"{prefix}***MASKED***{suffix}"
        result = re.sub(r'(["\']?(?:consumer_secret|consumer_key|secret|password|token)["\']?\s*[:=]\s*["\'])([^"\']+)(["\'])', replace_kv, result, flags=re.IGNORECASE)
        return result


def setup_logger(name: str = "pixeltech", log_file: Optional[str] = None, level: int = logging.INFO) -> logging.Logger:
    """Configures and returns a centralized logger with rotation and credential masking."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(level)
    target_file = log_file or DEFAULT_LOG_FILE

    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    mask_filter = CredentialMaskingFilter()

    # File handler (10MB max, 5 backups)
    file_handler = RotatingFileHandler(
        target_file,
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8"
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)
    file_handler.addFilter(mask_filter)
    logger.addHandler(file_handler)

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    console_handler.addFilter(mask_filter)
    logger.addHandler(console_handler)

    return logger


def generate_operation_id(prefix: str = "op") -> str:
    """Generates a traceable operation ID."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    uid = uuid.uuid4().hex[:6]
    return f"{prefix}_{timestamp}_{uid}"


# Primary application logger
logger = setup_logger("pixeltech")
