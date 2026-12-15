"""
Main Application Entry Point for PixelTech Scanner.
Launches the PySide6 desktop application with high-DPI support, custom styling,
and robust path configuration.
"""

import os
import sys

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# Path and Cache management via PathManager
from core.path_manager import paths
if os.path.exists("D:\\"):
    os.environ.setdefault("TEMP", r"D:\Temp")
    os.environ.setdefault("TMP", r"D:\Temp")
    os.environ.setdefault("PYTHONPYCACHEPREFIX", r"D:\PythonCache")
    os.environ.setdefault("PIP_CACHE_DIR", r"D:\PythonCache\pip")
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", r"D:\Playwright\browsers")

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon

from app.styles.theme import MAIN_STYLESHEET
from app.styles.icons import get_icon
from app.main_window import MainWindow
from core.logging_manager import logger


def main():
    logger.info("Starting PixelTech Scanner Personal Edition desktop application...")

    # Set Windows AppUserModelID for taskbar icon grouping
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("YourBrand.PixelTechScanner.2.0")
    except Exception:
        pass

    app = QApplication(sys.argv)
    app.setApplicationName("PixelTech Scanner")
    app.setOrganizationName("YourBrand")
    app.setWindowIcon(get_icon("dashboard", color="#38BDF8", size=32))
    app.setStyleSheet(MAIN_STYLESHEET)

    window = MainWindow()
    window.show()

    logger.info("Main window displayed successfully.")
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
