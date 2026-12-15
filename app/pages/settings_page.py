"""
Settings Page for PixelTech Scanner.
Manage WooCommerce API keys, scraping timeouts, stock ordering optimization,
description replacement rules, and database backups.
"""

import os
import json
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QSpinBox, QDoubleSpinBox, QCheckBox, QFrame,
    QMessageBox, QScrollArea, QFileDialog
)
from PySide6.QtCore import Qt

from core.woo_client import woo_client
from database.database_manager import db_manager
from app.widgets.async_worker import WorkerThread
from core.logging_manager import logger

CONFIG_FILE = r"D:\PixelTechScanner\config\settings.json"


class SettingsPage(QWidget):
    """View and update application settings."""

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
        wf_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #0F172A;")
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

        self.btn_test_woo = QPushButton("🔌 Test WooCommerce Connection")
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
        sf_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #0F172A;")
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
        df_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #0F172A;")
        df_layout.addWidget(df_title)

        df_layout.addWidget(QLabel("Target Store Name (Destination identity):"))
        self.target_name_edit = QLineEdit("YourBrand")
        df_layout.addWidget(self.target_name_edit)

        df_layout.addWidget(QLabel("Suppliers / Competitor Names to Replace (comma-separated):"))
        self.suppliers_replace_edit = QLineEdit("SupplierA, Supplier A, suppliera, SupplierB, Supplier B, supplierb")
        df_layout.addWidget(self.suppliers_replace_edit)

        layout.addWidget(desc_frame)

        # Section 4: Database Storage & Backups
        db_frame = QFrame()
        db_frame.setProperty("class", "contentCard")
        db_layout = QVBoxLayout(db_frame)
        db_layout.setSpacing(10)

        db_title = QLabel("SQLite Database Maintenance & Snapshots")
        db_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #0F172A;")
        db_layout.addWidget(db_title)

        db_layout.addWidget(QLabel(f"Database Path: {db_manager.db_path}"))

        db_btn_row = QHBoxLayout()
        self.btn_backup = QPushButton("💾 Create Database Backup Snapshot")
        self.btn_backup.setProperty("class", "secondaryBtn")
        self.btn_backup.clicked.connect(self.backup_database)
        db_btn_row.addWidget(self.btn_backup)

        self.btn_restore = QPushButton("📂 Restore Database from Backup")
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

        self.btn_save = QPushButton("Save Settings")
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
            woo_client.store_url = self.store_url_edit.text()
            woo_client.consumer_key = self.ck_edit.text()
            woo_client.consumer_secret = self.cs_edit.text()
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
                "db_path": db_manager.db_path,
                "exports_dir": r"D:\PixelTechScanner\exports",
                "backups_dir": r"D:\PixelTechScanner\backups",
                "logs_dir": r"D:\PixelTechScanner\logs"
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
        self.woo_status_lbl.setStyleSheet("color: #2563EB;")

        self.worker = WorkerThread(woo_client.test_connection)
        self.worker.finished.connect(self.on_test_finished)
        self.worker.error.connect(self.on_test_error)
        self.worker.start()

    def on_test_finished(self, result):
        success, msg, info = result
        self.btn_test_woo.setEnabled(True)
        if success:
            self.woo_status_lbl.setText(f"✓ {msg}")
            self.woo_status_lbl.setStyleSheet("color: #059669; font-weight: 600;")
            QMessageBox.information(self, "Connection Successful", f"Connected successfully to YourBrand store!\n{msg}")
        else:
            self.woo_status_lbl.setText(f"✕ {msg}")
            self.woo_status_lbl.setStyleSheet("color: #DC2626; font-weight: 600;")
            QMessageBox.warning(self, "Connection Test", f"Could not connect to WooCommerce:\n{msg}")

    def on_test_error(self, err):
        self.btn_test_woo.setEnabled(True)
        self.woo_status_lbl.setText(f"✕ Error: {err}")
        self.woo_status_lbl.setStyleSheet("color: #DC2626; font-weight: 600;")

    def backup_database(self):
        try:
            backup_path = db_manager.backup_database()
            QMessageBox.information(self, "Backup Created", f"Database snapshot saved successfully:\n{backup_path}")
        except Exception as e:
            QMessageBox.critical(self, "Backup Error", f"Failed to create database backup:\n{e}")

    def restore_database(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Select Backup File", r"D:\PixelTechScanner\backups", "SQLite DB (*.db)")
        if file_path:
            confirm = QMessageBox.question(
                self,
                "Confirm Restore",
                f"Are you sure you want to restore database from:\n{file_path}?\n\nCurrent database will be backed up first.",
                QMessageBox.Yes | QMessageBox.No
            )
            if confirm == QMessageBox.Yes:
                ok = db_manager.restore_database(file_path)
                if ok:
                    QMessageBox.information(self, "Restore Successful", "Database restored successfully!")
                else:
                    QMessageBox.critical(self, "Restore Failed", "Could not restore database from selected file.")
