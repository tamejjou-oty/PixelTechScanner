"""
Path and Environment Manager for PixelTech Scanner (Personal Edition).
Provides intelligent storage path resolution with D: drive preference and multi-PC fallback.
"""

import os
import sys
from pathlib import Path
from typing import Optional


def is_writable_dir(path: Path) -> bool:
    """Check if a directory exists and is writable, or can be created."""
    try:
        path.mkdir(parents=True, exist_ok=True)
        test_file = path / ".write_test"
        test_file.write_text("ok")
        test_file.unlink()
        return True
    except Exception:
        return False


class PathManager:
    """Manages application paths across developer machines and deployed Windows PCs."""

    def __init__(self):
        self._data_dir: Optional[Path] = None
        self._init_paths()

    def _init_paths(self):
        # 1. Primary candidate: D:\PixelTechScanner
        d_drive_target = Path(r"D:\PixelTechScanner")
        
        # Check if D:\ exists and is writable
        if os.path.exists("D:\\") and is_writable_dir(d_drive_target):
            self._data_dir = d_drive_target
        else:
            # 2. Fallback candidate: %APPDATA%\PixelTechScanner
            appdata = os.environ.get("APPDATA")
            if appdata:
                appdata_target = Path(appdata) / "PixelTechScanner"
                if is_writable_dir(appdata_target):
                    self._data_dir = appdata_target

            # 3. Last-resort fallback: Directory of executable / script
            if self._data_dir is None:
                if getattr(sys, "frozen", False):
                    self._data_dir = Path(sys.executable).parent / "data"
                else:
                    self._data_dir = Path(__file__).resolve().parent.parent / "data"
                self._data_dir.mkdir(parents=True, exist_ok=True)

    @property
    def data_dir(self) -> Path:
        return self._data_dir

    @property
    def db_path(self) -> Path:
        p = self._data_dir / "database" / "scanner.db"
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def backups_dir(self) -> Path:
        p = self._data_dir / "backups"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def exports_dir(self) -> Path:
        p = self._data_dir / "exports"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def logs_dir(self) -> Path:
        p = self._data_dir / "logs"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def config_dir(self) -> Path:
        # Check if project root config exists (development / portable mode)
        root_config = Path(__file__).resolve().parent.parent / "config"
        if root_config.exists() and any(root_config.glob("*.json")):
            return root_config
        # Otherwise use data_dir config
        p = self._data_dir / "config"
        p.mkdir(parents=True, exist_ok=True)
        return p


# Global Singleton
paths = PathManager()
