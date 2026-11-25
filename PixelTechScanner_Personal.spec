# -*- mode: python ; coding: utf-8 -*-

import os
import sys

block_cipher = None
project_root = r"D:\PixelTechScanner"

datas = [
    (os.path.join(project_root, "config"), "config"),
]

hiddenimports = [
    "PySide6.QtCore",
    "PySide6.QtGui",
    "PySide6.QtWidgets",
    "PySide6.QtSvg",
    "openpyxl",
    "bs4",
    "lxml",
    "requests",
    "sqlite3",
    "core.backup_manager",
    "core.path_manager",
    "core.seo_generator",
    "core.logging_manager",
    "core.import_engine",
    "core.update_engine",
    "core.pricing_engine",
    "core.duplicate_detector",
    "core.description_cleaner",
    "core.comparison_engine",
    "core.woo_client",
    "suppliers.suppliera.suppliera_supplier",
    "suppliers.supplierb.supplierb_supplier",
    "app.pages.dashboard_page",
    "app.pages.import_page",
    "app.pages.update_page",
    "app.pages.tracked_products_page",
    "app.pages.category_rules_page",
    "app.pages.review_queue_page",
    "app.pages.history_reports_page",
    "app.pages.supplier_page",
    "app.pages.notifications_page",
    "app.pages.settings_page",
    "app.dialogs.repair_dialog",
    "app.dialogs.product_preview_dialog",
    "app.dialogs.rule_dialog",
    "app.widgets.top_bar",
    "app.widgets.badge",
    "app.widgets.stat_card",
    "app.widgets.async_worker",
    "app.styles.icons",
    "app.styles.theme",
]

a = Analysis(
    [os.path.join(project_root, "app", "main.py")],
    pathex=[project_root],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "pandas", "numpy", "scipy"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PixelTechScanner",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="PixelTechScanner",
)
