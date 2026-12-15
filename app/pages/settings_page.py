"""
Settings Page for PixelTech Scanner Personal Edition.
Manage WooCommerce API keys, scraping timeouts, stock ordering optimization,
description replacement rules, and portable .ptbak encrypted backups.
"""

import os
import json
from pathlib import Path
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QSpinBox, QDoubleSpinBox, QCheckBox, QFrame,
    QMessageBox, QScrollArea, QFileDialog, QInputDialog
)
from PySide6.QtCore import Qt

from core.woo_client import woo_client
from database.database_manager import db_manager
from core.path_manager import paths
from core.backup_manager import backup_manager
from app.widgets.async_worker import WorkerThread
from core.logging_manager import logger
from app.styles.icons import get_icon
from app.styles.theme import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_DANGER,
    COLOR_TEXT_PRIMARY, COLOR_TEXT_MUTED
)

CONFIG_FILE = str(paths.config_dir / "settings.json")


class SettingsPage(QWidget):
    """View and update application settings with multi-PC storage support."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.worker = None
        self.init_ui()
        self.load_settings()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(24, 20, 24, 20)
        main_layout.setSpacing(14)

        # Header
        title_box = QVBoxLayout()
        title = QLabel("Application Settings & Configuration")
        title.setProperty("class", "pageHeaderTitle")
        subtitle = QLabel("Configure WooCommerce API integration, scraper safety limits, and database backups.")
        subtitle.setProperty("class", "pageHeaderSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        main_layout.addLayout(title_box)

        # Scroll Area for configuration forms
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_content = QWidget()
        layout = QVBoxLayout(scroll_content)
        layout.setSpacing(16)

        # Section 1: WooCommerce Connection
        woo_frame = QFrame()
        woo_frame.setProperty("class", "contentCard")
        wf_layout = QVBoxLayout(woo_frame)
        wf_layout.setSpacing(10)

        wf_title = QLabel("WooCommerce REST API Configuration")
        wf_title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {COLOR_TEXT_PRIMARY};")
        wf_layout.addWidget(wf_title)

        wf_layout.addWidget(QLabel("Store URL:"))
        self.store_url_edit = QLineEdit()
        self.store_url_edit.setPlaceholderText("https://yourstore.example")
        wf_layout.addWidget(self.store_url_edit)

        key_row = QHBoxLayout()
        k_box = QVBoxLayout()
        k_box.addWidget(QLabel("Consumer Key (ck_...):"))
        self.ck_edit = QLineEdit()
        self.ck_edit.setEchoMode(QLineEdit.PasswordEchoOnEdit)
        self.ck_edit.setPlaceholderText("ck_xxxxxxxxxxxxxxxxxxxxxxxxxxxx")
        k_box.addWidget(self.ck_edit)
        key_row.addLayout(k_box)

        s_box = QVBoxLayout()
        s_box.addWidget(QLabel("Consumer Secret (cs_...):"))
        self.cs_edit = QLineEdit()
        self.cs_edit.setEchoMode(QLineEdit.Password)
        self.cs_edit.setPlaceholderText("cs_xxxxxxxxxxxxxxxxxxxxxxxxxxxx")
        s_box.addWidget(self.cs_edit)
        key_row.addLayout(s_box)
        wf_layout.addLayout(key_row)

        test_row = QHBoxLayout()
        self.chk_verify_ssl = QCheckBox("Verify SSL Certificates")
        self.chk_verify_ssl.setChecked(True)
        test_row.addWidget(self.chk_verify_ssl)

        test_row.addStretch()

        self.btn_test_woo = QPushButton(" Test WooCommerce Connection")
        self.btn_test_woo.setIcon(get_icon("activity", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_test_woo.setProperty("class", "secondaryBtn")
        self.btn_test_woo.clicked.connect(self.test_woo_connection)
        test_row.addWidget(self.btn_test_woo)
        wf_layout.addLayout(test_row)

        self.woo_status_lbl = QLabel("")
        wf_layout.addWidget(self.woo_status_lbl)

        layout.addWidget(woo_frame)

        # Section 2: Scanning Safety & Optimization
        scan_frame = QFrame()
        scan_frame.setProperty("class", "contentCard")
        sf_layout = QVBoxLayout(scan_frame)
        sf_layout.setSpacing(10)

        sf_title = QLabel("Scraping Engine Limits & Safety")
        sf_title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {COLOR_TEXT_PRIMARY};")
        sf_layout.addWidget(sf_title)

        s_row = QHBoxLayout()
        t_box = QVBoxLayout()
        t_box.addWidget(QLabel("Request Timeout (seconds):"))
        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(5, 120)
        self.timeout_spin.setValue(30)
        t_box.addWidget(self.timeout_spin)
        s_row.addLayout(t_box)

        r_box = QVBoxLayout()
        r_box.addWidget(QLabel("Rate Limit Delay (seconds between requests):"))
        self.delay_spin = QDoubleSpinBox()
        self.delay_spin.setRange(0.2, 10.0)
        self.delay_spin.setSingleStep(0.5)
        self.delay_spin.setValue(1.0)
        r_box.addWidget(self.delay_spin)
        s_row.addLayout(r_box)

        sf_layout.addLayout(s_row)

        self.chk_opt_stock = QCheckBox("Enable Category Stock Ordering Optimization (Stop at first confirmed 'Rupture de stock')")
        self.chk_opt_stock.setChecked(True)
        sf_layout.addWidget(self.chk_opt_stock)

        self.chk_review_import = QCheckBox("Require Explicit Approval Before Creating Products in WooCommerce (Strict Safety)")
        self.chk_review_import.setChecked(True)
        sf_layout.addWidget(self.chk_review_import)

        self.chk_review_update = QCheckBox("Require Explicit Approval Before Modifying Prices in WooCommerce (Strict Safety)")
        self.chk_review_update.setChecked(True)
        sf_layout.addWidget(self.chk_review_update)

        layout.addWidget(scan_frame)

        # Section 3: Description Cleaning & Replacements
        desc_frame = QFrame()
        desc_frame.setProperty("class", "contentCard")
        df_layout = QVBoxLayout(desc_frame)
        df_layout.setSpacing(10)

        df_title = QLabel("Description Cleaning & Brand Protection")
        df_title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {COLOR_TEXT_PRIMARY};")
        df_layout.addWidget(df_title)

        df_layout.addWidget(QLabel("Target Store Name (Destination identity):"))
        self.target_name_edit = QLineEdit("YourBrand")
        df_layout.addWidget(self.target_name_edit)

        df_layout.addWidget(QLabel("Suppliers / Competitor Names to Replace (comma-separated):"))
        self.suppliers_replace_edit = QLineEdit("SupplierA, Supplier A, suppliera, SupplierB, Supplier B, supplierb")
        df_layout.addWidget(self.suppliers_replace_edit)

        layout.addWidget(desc_frame)

        # Section 4: Portable Backup & Restore (.ptbak)
        db_frame = QFrame()
        db_frame.setProperty("class", "contentCard")
        db_layout = QVBoxLayout(db_frame)
        db_layout.setSpacing(10)

        db_title = QLabel("Portable Backup & Multi-PC Synchronization (.ptbak)")
        db_title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {COLOR_TEXT_PRIMARY};")
        db_layout.addWidget(db_title)

        db_layout.addWidget(QLabel(f"Active Storage Directory: {paths.data_dir}"))
        db_layout.addWidget(QLabel(f"SQLite Database: {paths.db_path}"))

        db_btn_row = QHBoxLayout()
        self.btn_backup = QPushButton(" Export Backup Package (.ptbak)")
        self.btn_backup.setIcon(get_icon("download", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_backup.setProperty("class", "secondaryBtn")
        self.btn_backup.clicked.connect(self.backup_database)
        db_btn_row.addWidget(self.btn_backup)

        self.btn_restore = QPushButton(" Restore Package from .ptbak")
        self.btn_restore.setIcon(get_icon("upload", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_restore.setProperty("class", "secondaryBtn")
        self.btn_restore.clicked.connect(self.restore_database)
        db_btn_row.addWidget(self.btn_restore)
        db_btn_row.addStretch()

        db_layout.addLayout(db_btn_row)
        layout.addWidget(db_frame)

        scroll.setWidget(scroll_content)
        main_layout.addWidget(scroll, 1)

        # Footer Save Button
        save_bar = QHBoxLayout()
        save_bar.addStretch()

        self.btn_save = QPushButton(" Save Settings")
        self.btn_save.setIcon(get_icon("save", color="#FFFFFF", size=14))
        self.btn_save.setProperty("class", "primaryBtn")
        self.btn_save.clicked.connect(self.save_settings)
        save_bar.addWidget(self.btn_save)

        main_layout.addLayout(save_bar)

    def load_settings(self):
        if not os.path.exists(CONFIG_FILE):
            return

        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)

            woo = data.get("woocommerce", {})
            self.store_url_edit.setText(woo.get("store_url", "https://yourstore.example"))
            self.ck_edit.setText(woo.get("consumer_key", ""))
            self.cs_edit.setText(woo.get("consumer_secret", ""))
            self.chk_verify_ssl.setChecked(woo.get("verify_ssl", True))

            scanning = data.get("scanning", {})
            self.timeout_spin.setValue(scanning.get("default_timeout", 30))
            self.delay_spin.setValue(scanning.get("rate_limit_delay", 1.0))
            self.chk_opt_stock.setChecked(scanning.get("use_stock_ordering_optimization", True))

            safety = data.get("safety", {})
            self.chk_review_import.setChecked(safety.get("review_before_import", True))
            self.chk_review_update.setChecked(safety.get("review_before_update", True))

            rep = data.get("replacements", {})
            self.target_name_edit.setText(rep.get("target_company", "YourBrand"))
            sup_list = rep.get("suppliers_to_replace", ["SupplierA", "SupplierB"])
            self.suppliers_replace_edit.setText(", ".join(sup_list))

            # Update live client
            woo_client.store_url = self.store_url_edit.text().strip()
            woo_client.consumer_key = self.ck_edit.text().strip()
            woo_client.consumer_secret = self.cs_edit.text().strip()
            woo_client.verify_ssl = self.chk_verify_ssl.isChecked()

        except Exception as e:
            logger.error(f"Error loading settings: {e}")

    def save_settings(self):
        sup_list = [s.strip() for s in self.suppliers_replace_edit.text().split(",") if s.strip()]

        data = {
            "woocommerce": {
                "store_url": self.store_url_edit.text().strip(),
                "consumer_key": self.ck_edit.text().strip(),
                "consumer_secret": self.cs_edit.text().strip(),
                "verify_ssl": self.chk_verify_ssl.isChecked(),
                "timeout": self.timeout_spin.value()
            },
            "storage": {
                "db_path": str(paths.db_path),
                "exports_dir": str(paths.exports_dir),
                "backups_dir": str(paths.backups_dir),
                "logs_dir": str(paths.logs_dir)
            },
            "scanning": {
                "default_timeout": self.timeout_spin.value(),
                "max_retries": 3,
                "rate_limit_delay": self.delay_spin.value(),
                "use_stock_ordering_optimization": self.chk_opt_stock.isChecked(),
                "headless": True
            },
            "safety": {
                "review_before_import": self.chk_review_import.isChecked(),
                "review_before_update": self.chk_review_update.isChecked(),
                "automatic_price_update": False,
                "automatic_stock_update": False
            },
            "replacements": {
                "target_company": self.target_name_edit.text().strip(),
                "suppliers_to_replace": sup_list
            }
        }

        try:
            paths.config_dir.mkdir(parents=True, exist_ok=True)
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)

            # Update live woo client
            woo_client.store_url = self.store_url_edit.text().strip()
            woo_client.consumer_key = self.ck_edit.text().strip()
            woo_client.consumer_secret = self.cs_edit.text().strip()
            woo_client.verify_ssl = self.chk_verify_ssl.isChecked()

            QMessageBox.information(self, "Settings Saved", "Application settings have been saved successfully.")
        except Exception as e:
            logger.error(f"Failed to save settings: {e}")
            QMessageBox.critical(self, "Error", f"Failed saving settings:\n{e}")

    def test_woo_connection(self):
        woo_client.store_url = self.store_url_edit.text().strip()
        woo_client.consumer_key = self.ck_edit.text().strip()
        woo_client.consumer_secret = self.cs_edit.text().strip()
        woo_client.verify_ssl = self.chk_verify_ssl.isChecked()

        if not woo_client.is_configured():
            QMessageBox.warning(self, "Missing Credentials", "Please enter Store URL, Consumer Key, and Consumer Secret.")
            return

        self.btn_test_woo.setEnabled(False)
        self.woo_status_lbl.setText("Testing connection to WooCommerce...")
        self.woo_status_lbl.setStyleSheet(f"color: {COLOR_PRIMARY};")

        self.worker = WorkerThread(woo_client.test_connection)
        self.worker.finished.connect(self.on_test_finished)
        self.worker.error.connect(self.on_test_error)
        self.worker.start()

    def on_test_finished(self, result):
        success, msg, info = result
        self.btn_test_woo.setEnabled(True)
        if success:
            self.woo_status_lbl.setText(f"✓ {msg}")
            self.woo_status_lbl.setStyleSheet(f"color: {COLOR_SUCCESS}; font-weight: 600;")
            QMessageBox.information(self, "Connection Successful", f"Connected successfully to YourBrand store!\n{msg}")
        else:
            self.woo_status_lbl.setText(f"✕ {msg}")
            self.woo_status_lbl.setStyleSheet(f"color: {COLOR_DANGER}; font-weight: 600;")
            QMessageBox.warning(self, "Connection Test", f"Could not connect to WooCommerce:\n{msg}")

    def on_test_error(self, err):
        self.btn_test_woo.setEnabled(True)
        self.woo_status_lbl.setText(f"✕ Error: {err}")
        self.woo_status_lbl.setStyleSheet(f"color: {COLOR_DANGER}; font-weight: 600;")

    def backup_database(self):
        """Creates a portable .ptbak archive with optional password encryption."""
        # Ask user if they wish to password protect the backup
        password, ok = QInputDialog.getText(
            self,
            "Backup Password Protection",
            "Optional: Enter password to encrypt API keys and data in this backup\n(Leave blank for standard unencrypted backup):",
            QLineEdit.Password
        )
        if not ok:
            return

        pwd = password.strip() if password and password.strip() else None

        default_dir = str(paths.backups_dir)
        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Backup Package",
            default_dir,
            "PixelTech Backup (*.ptbak)"
        )
        if not save_path:
            return

        if not save_path.endswith(".ptbak"):
            save_path += ".ptbak"

        try:
            res_path = backup_manager.create_backup(target_path=save_path, password=pwd)
            enc_msg = " (Password Protected)" if pwd else " (Standard)"
            QMessageBox.information(
                self,
                "Backup Successful",
                f"Backup package created successfully{enc_msg}:\n\n{res_path}\n\n"
                f"You can copy this single .ptbak file to any other Windows PC."
            )
        except Exception as e:
            logger.error(f"Backup failed: {e}")
            QMessageBox.critical(self, "Backup Error", f"Failed to create backup package:\n{e}")

    def restore_database(self):
        """Restores from a .ptbak archive with manifest verification and password prompt."""
        default_dir = str(paths.backups_dir)
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Backup Package",
            default_dir,
            "PixelTech Backup (*.ptbak);;SQLite DB (*.db)"
        )
        if not file_path:
            return

        if file_path.endswith(".db"):
            # Legacy raw SQLite file restore
            confirm = QMessageBox.question(
                self,
                "Confirm Restore",
                f"Restore raw SQLite database from:\n{file_path}?",
                QMessageBox.Yes | QMessageBox.No
            )
            if confirm == QMessageBox.Yes:
                ok = db_manager.restore_database(file_path)
                if ok:
                    QMessageBox.information(self, "Restore Successful", "Database restored successfully!")
                else:
                    QMessageBox.critical(self, "Restore Failed", "Could not restore database from selected file.")
            return

        # .ptbak archive restore
        verif = backup_manager.verify_backup(file_path)
        pwd = None
        if verif.get("requires_password"):
            password, ok = QInputDialog.getText(
                self,
                "Backup Password Required",
                "This backup package is encrypted.\nEnter the password used during creation:",
                QLineEdit.Password
            )
            if not ok or not password:
                return
            pwd = password.strip()
            verif = backup_manager.verify_backup(file_path, password=pwd)
            if not verif.get("valid"):
                QMessageBox.critical(self, "Decryption Error", f"Cannot decrypt backup: {verif.get('error')}")
                return

        manifest = verif.get("manifest", {})
        msg = (
            f"Restore Backup Package?\n\n"
            f"• Source: {Path(file_path).name}\n"
            f"• Created: {manifest.get('created_at', 'Unknown')[:19]}\n"
            f"• Products in package: {manifest.get('product_count', 0)}\n"
            f"• Rules in package: {manifest.get('rule_count', 0)}\n\n"
            f"A safety copy of your current database will be saved automatically before restoring."
        )
        confirm = QMessageBox.question(self, "Confirm Restore", msg, QMessageBox.Yes | QMessageBox.No)
        if confirm == QMessageBox.Yes:
            res = backup_manager.restore_backup(file_path, password=pwd)
            if res.get("success"):
                self.load_settings()
                QMessageBox.information(
                    self,
                    "Restore Completed",
                    f"Backup package restored successfully!\n\n"
                    f"Safety snapshot saved to:\n{res.get('safety_backup')}"
                )
            else:
                QMessageBox.critical(self, "Restore Error", f"Failed restoring backup:\n{res.get('error')}")
