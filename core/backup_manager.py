"""
Backup and Restore Manager for PixelTech Scanner Personal Edition.
Creates and restores .ptbak portable archives containing SQLite database,
pricing rules, category mappings, and configuration with optional password protection.
"""

import os
import io
import json
import shutil
import zipfile
import sqlite3
import hashlib
import hmac
import secrets
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, Tuple

from core.path_manager import paths
from core.logging_manager import logger

BACKUP_VERSION = "2.0.0"
APP_NAME = "PixelTech Scanner"
EDITION = "Personal Edition"


def _derive_keys(password: str, salt: bytes) -> Tuple[bytes, bytes]:
    """Derive 32-byte encryption key and 32-byte HMAC key from password using PBKDF2."""
    master = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, iterations=100000, dklen=64)
    return master[:32], master[32:]


def _encrypt_bytes(data: bytes, password: str) -> bytes:
    """Encrypts bytes using PBKDF2 keystream with HMAC-SHA256 authentication tag."""
    salt = secrets.token_bytes(16)
    enc_key, mac_key = _derive_keys(password, salt)

    # Keystream generation using iterative SHA-256 blocks
    keystream = bytearray()
    counter = 0
    while len(keystream) < len(data):
        block = hashlib.sha256(enc_key + counter.to_bytes(4, 'big')).digest()
        keystream.extend(block)
        counter += 1

    ciphertext = bytes(b ^ k for b, k in zip(data, keystream[:len(data)]))
    tag = hmac.new(mac_key, salt + ciphertext, hashlib.sha256).digest()
    return salt + tag + ciphertext


def _decrypt_bytes(payload: bytes, password: str) -> bytes:
    """Decrypts bytes and validates HMAC-SHA256 authentication tag."""
    if len(payload) < 48:
        raise ValueError("Invalid encrypted payload (too short).")

    salt = payload[:16]
    tag = payload[16:48]
    ciphertext = payload[48:]

    enc_key, mac_key = _derive_keys(password, salt)
    expected_tag = hmac.new(mac_key, salt + ciphertext, hashlib.sha256).digest()

    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("Decryption failed: Incorrect password or corrupted backup file.")

    keystream = bytearray()
    counter = 0
    while len(keystream) < len(ciphertext):
        block = hashlib.sha256(enc_key + counter.to_bytes(4, 'big')).digest()
        keystream.extend(block)
        counter += 1

    return bytes(c ^ k for c, k in zip(ciphertext, keystream[:len(ciphertext)]))


def _calculate_file_hash(path: Path) -> str:
    """Calculate SHA-256 hash of a file."""
    if not path.exists():
        return ""
    hasher = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


class BackupManager:
    """Handles .ptbak creation, verification, and restoration."""

    def __init__(self):
        self.backups_dir = paths.backups_dir
        self.db_path = paths.db_path
        self.config_dir = paths.config_dir

    def create_backup(
        self,
        target_path: Optional[str] = None,
        password: Optional[str] = None,
        include_db: bool = True,
        include_config: bool = True
    ) -> str:
        """
        Creates a complete .ptbak archive containing SQLite DB and configurations.
        Returns the absolute path to the generated backup archive.
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        if not target_path:
            filename = f"PixelTech_Backup_{timestamp}.ptbak"
            target_path = str(self.backups_dir / filename)

        target_file = Path(target_path)
        target_file.parent.mkdir(parents=True, exist_ok=True)

        manifest = {
            "app": APP_NAME,
            "edition": EDITION,
            "version": BACKUP_VERSION,
            "created_at": datetime.now().isoformat(),
            "has_db": include_db and self.db_path.exists(),
            "has_config": include_config,
            "is_password_protected": bool(password),
            "db_checksum": "",
            "product_count": 0,
            "rule_count": 0,
            "files": []
        }

        # Safe DB snapshot using sqlite3 online backup API
        temp_db_bytes = b""
        if include_db and self.db_path.exists():
            self.backups_dir.mkdir(parents=True, exist_ok=True)
            temp_db_path = self.backups_dir / f"temp_{timestamp}.db"
            try:
                src_conn = sqlite3.connect(str(self.db_path))
                dst_conn = sqlite3.connect(str(temp_db_path))
                src_conn.backup(dst_conn)
                
                # Fetch product and rule counts for manifest
                cur = dst_conn.cursor()
                try:
                    cur.execute("SELECT COUNT(*) FROM tracked_products")
                    manifest["product_count"] = cur.fetchone()[0]
                except Exception:
                    pass
                try:
                    cur.execute("SELECT COUNT(*) FROM category_pricing_rules")
                    manifest["rule_count"] = cur.fetchone()[0]
                except Exception:
                    pass

                dst_conn.close()
                src_conn.close()

                with open(temp_db_path, "rb") as f:
                    temp_db_bytes = f.read()

                manifest["db_checksum"] = hashlib.sha256(temp_db_bytes).hexdigest()
            finally:
                if temp_db_path.exists():
                    temp_db_path.unlink()

        # Build ZIP archive in-memory or on disk
        with zipfile.ZipFile(target_file, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            # Add DB
            if temp_db_bytes:
                data_to_write = temp_db_bytes
                if password:
                    data_to_write = _encrypt_bytes(data_to_write, password)
                zf.writestr("database/scanner.db", data_to_write)
                manifest["files"].append("database/scanner.db")

            # Add Config JSONs
            if include_config and self.config_dir.exists():
                for cfg_file in self.config_dir.glob("*.json"):
                    with open(cfg_file, "rb") as f:
                        cfg_bytes = f.read()
                    data_to_write = cfg_bytes
                    if password:
                        data_to_write = _encrypt_bytes(data_to_write, password)
                    arc_name = f"config/{cfg_file.name}"
                    zf.writestr(arc_name, data_to_write)
                    manifest["files"].append(arc_name)

            # Write manifest.json
            zf.writestr("manifest.json", json.dumps(manifest, indent=2))

        logger.info(f"Backup created successfully: {target_file} ({os.path.getsize(target_file)} bytes)")
        return str(target_file)

    def verify_backup(self, backup_path: str, password: Optional[str] = None) -> Dict[str, Any]:
        """
        Inspects and validates a .ptbak archive without restoring it.
        """
        bp = Path(backup_path)
        if not bp.exists():
            return {"valid": False, "error": f"File does not exist: {backup_path}"}

        try:
            with zipfile.ZipFile(bp, "r") as zf:
                if "manifest.json" not in zf.namelist():
                    return {"valid": False, "error": "Invalid archive: manifest.json missing"}

                manifest_data = json.loads(zf.read("manifest.json").decode("utf-8"))
                is_protected = manifest_data.get("is_password_protected", False)

                if is_protected and not password:
                    return {
                        "valid": False,
                        "requires_password": True,
                        "manifest": manifest_data,
                        "error": "This backup is password-protected. Please enter password."
                    }

                # If protected and password provided, verify decryption of first file
                if is_protected and password:
                    for f in manifest_data.get("files", []):
                        if f in zf.namelist():
                            raw = zf.read(f)
                            _decrypt_bytes(raw, password)
                            break

                return {
                    "valid": True,
                    "requires_password": False,
                    "manifest": manifest_data,
                    "file_size": bp.stat().st_size,
                    "error": None
                }
        except zipfile.BadZipFile:
            return {"valid": False, "error": "Corrupt or unreadable zip archive."}
        except Exception as e:
            return {"valid": False, "error": str(e)}

    def restore_backup(
        self,
        backup_path: str,
        password: Optional[str] = None,
        restore_db: bool = True,
        restore_config: bool = True
    ) -> Dict[str, Any]:
        """
        Restores SQLite database and/or configurations from a .ptbak archive.
        Creates an automatic safety snapshot before restoring.
        """
        verification = self.verify_backup(backup_path, password)
        if not verification.get("valid"):
            return {"success": False, "error": verification.get("error", "Verification failed")}

        manifest = verification["manifest"]
        is_protected = manifest.get("is_password_protected", False)

        # 1. Create safety pre-restore backup of current state
        pre_restore_dir = self.backups_dir / f"pre_restore_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        pre_restore_dir.mkdir(parents=True, exist_ok=True)
        try:
            if self.db_path.exists():
                shutil.copy2(self.db_path, pre_restore_dir / self.db_path.name)
            if self.config_dir.exists():
                cfg_copy = pre_restore_dir / "config"
                cfg_copy.mkdir(exist_ok=True)
                for f in self.config_dir.glob("*.json"):
                    shutil.copy2(f, cfg_copy / f.name)
        except Exception as e:
            logger.warning(f"Could not complete pre-restore safety copy: {e}")

        # 2. Extract and restore contents
        restored_items = []
        try:
            with zipfile.ZipFile(backup_path, "r") as zf:
                # Restore Database
                if restore_db and "database/scanner.db" in zf.namelist():
                    db_raw = zf.read("database/scanner.db")
                    if is_protected:
                        db_raw = _decrypt_bytes(db_raw, password)

                    # Verify checksum
                    if manifest.get("db_checksum"):
                        calc_checksum = hashlib.sha256(db_raw).hexdigest()
                        if calc_checksum != manifest["db_checksum"]:
                            raise ValueError("Database checksum mismatch! File may be corrupted.")

                    self.db_path.parent.mkdir(parents=True, exist_ok=True)
                    with open(self.db_path, "wb") as f:
                        f.write(db_raw)
                    restored_items.append("database")

                # Restore Configurations
                if restore_config:
                    for name in zf.namelist():
                        if name.startswith("config/") and name.endswith(".json"):
                            cfg_raw = zf.read(name)
                            if is_protected:
                                cfg_raw = _decrypt_bytes(cfg_raw, password)
                            cfg_filename = Path(name).name
                            target_cfg = self.config_dir / cfg_filename
                            self.config_dir.mkdir(parents=True, exist_ok=True)
                            with open(target_cfg, "wb") as f:
                                f.write(cfg_raw)
                            restored_items.append(f"config:{cfg_filename}")

            logger.info(f"Backup restored successfully from {backup_path}. Restored: {restored_items}")
            return {
                "success": True,
                "manifest": manifest,
                "restored_items": restored_items,
                "safety_backup": str(pre_restore_dir),
                "error": None
            }
        except Exception as e:
            logger.error(f"Restore failed: {e}", exc_info=True)
            return {"success": False, "error": str(e)}


# Global Singleton
backup_manager = BackupManager()
