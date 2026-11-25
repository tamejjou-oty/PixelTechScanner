"""
Unit tests for core/backup_manager.py.
Verifies .ptbak archive creation, password protection, HMAC verification, and restoration.
"""

import os
import tempfile
import sqlite3
from pathlib import Path
from core.backup_manager import BackupManager, _encrypt_bytes, _decrypt_bytes


def test_encryption_decryption():
    test_data = b"Sensitive API credentials: ck_1234567890 cs_0987654321"
    password = "SuperSecretPassword123!"

    encrypted = _encrypt_bytes(test_data, password)
    assert encrypted != test_data
    assert len(encrypted) > len(test_data)

    decrypted = _decrypt_bytes(encrypted, password)
    assert decrypted == test_data

    # Wrong password must fail
    try:
        _decrypt_bytes(encrypted, "WrongPassword")
        assert False, "Should have raised ValueError"
    except ValueError:
        pass


def test_backup_and_restore_cycle(tmp_path):
    # Setup test paths
    db_file = tmp_path / "test_scanner.db"
    conn = sqlite3.connect(str(db_file))
    conn.execute("CREATE TABLE test_data (id INTEGER PRIMARY KEY, name TEXT);")
    conn.execute("INSERT INTO test_data (name) VALUES ('Test Product 1'), ('Test Product 2');")
    conn.commit()
    conn.close()

    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir()
    (cfg_dir / "settings.json").write_text('{"store": "test"}')

    bm = BackupManager()
    bm.db_path = db_file
    bm.config_dir = cfg_dir
    bm.backups_dir = tmp_path / "backups"

    # 1. Create unencrypted backup
    backup_file = bm.create_backup(target_path=str(tmp_path / "test_backup.ptbak"))
    assert Path(backup_file).exists()

    # 2. Verify backup
    res = bm.verify_backup(backup_file)
    assert res["valid"] is True
    assert res["manifest"]["app"] == "PixelTech Scanner"

    # 3. Create encrypted backup
    enc_backup_file = bm.create_backup(
        target_path=str(tmp_path / "test_backup_enc.ptbak"),
        password="MySecretPassword"
    )
    assert Path(enc_backup_file).exists()

    # Verify requires password
    res_enc = bm.verify_backup(enc_backup_file)
    assert res_enc["valid"] is False
    assert res_enc["requires_password"] is True

    # Verify with correct password
    res_enc_ok = bm.verify_backup(enc_backup_file, password="MySecretPassword")
    assert res_enc_ok["valid"] is True

    # 4. Restore test
    # Delete original data
    db_file.unlink()
    (cfg_dir / "settings.json").unlink()

    restore_res = bm.restore_backup(enc_backup_file, password="MySecretPassword")
    assert restore_res["success"] is True
    assert db_file.exists()
    assert (cfg_dir / "settings.json").exists()

    # Verify restored DB content
    conn = sqlite3.connect(str(db_file))
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM test_data")
    count = cur.fetchone()[0]
    conn.close()
    assert count == 2
