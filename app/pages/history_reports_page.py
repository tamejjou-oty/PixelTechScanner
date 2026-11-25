"""
History and Reports Page for PixelTech Scanner.
Provides inspection of operation history, snapshot logs, and export to CSV/XLSX.
"""

import os
import csv
from datetime import datetime
from typing import Tuple, List, Any
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QComboBox,
    QMessageBox, QFileDialog
)
from PySide6.QtCore import Qt

import openpyxl
from database.database_manager import db_manager
from core.path_manager import paths
from core.logging_manager import logger
from app.styles.icons import get_icon
from app.styles.theme import COLOR_PRIMARY, COLOR_TEXT_PRIMARY

EXPORTS_DIR = str(paths.exports_dir)
os.makedirs(EXPORTS_DIR, exist_ok=True)


class HistoryReportsPage(QWidget):
    """View operational logs and export data to CSV/XLSX."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.operations = []
        self.init_ui()
        self.load_history()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        # Header
        title_box = QVBoxLayout()
        title = QLabel("History & Operational Reports")
        title.setProperty("class", "pageHeaderTitle")
        subtitle = QLabel("Review past import, update, and scan operations, and export datasets to CSV or Excel.")
        subtitle.setProperty("class", "pageHeaderSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        layout.addLayout(title_box)

        # Export Controls Row
        export_bar = QHBoxLayout()
        export_bar.addWidget(QLabel("Export Dataset:"))

        self.dataset_combo = QComboBox()
        self.dataset_combo.addItems([
            "Tracked Products",
            "Operation Logs",
            "Review Queue"
        ])
        export_bar.addWidget(self.dataset_combo, 2)

        self.btn_export_csv = QPushButton(" Export to CSV")
        self.btn_export_csv.setIcon(get_icon("file-spreadsheet", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_export_csv.setProperty("class", "secondaryBtn")
        self.btn_export_csv.clicked.connect(self.export_csv)
        export_bar.addWidget(self.btn_export_csv)

        self.btn_export_xlsx = QPushButton(" Export to Excel (.xlsx)")
        self.btn_export_xlsx.setIcon(get_icon("file-spreadsheet", color="#FFFFFF", size=14))
        self.btn_export_xlsx.setProperty("class", "primaryBtn")
        self.btn_export_xlsx.clicked.connect(self.export_xlsx)
        export_bar.addWidget(self.btn_export_xlsx)

        export_bar.addStretch()

        self.btn_refresh = QPushButton(" Refresh Logs")
        self.btn_refresh.setIcon(get_icon("refresh", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_refresh.setProperty("class", "secondaryBtn")
        self.btn_refresh.clicked.connect(self.load_history)
        export_bar.addWidget(self.btn_refresh)

        layout.addLayout(export_bar)

        # Operations History Table
        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "Operation ID", "Type", "Supplier", "Category URL", "Processed", "Succeeded", "Failed", "Status"
        ])
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table, 1)

    def load_history(self):
        self.operations = db_manager.list_recent_operations(limit=100)
        self.table.setRowCount(len(self.operations))

        for row, op in enumerate(self.operations):
            self.table.setItem(row, 0, QTableWidgetItem(str(op["operation_id"])))
            self.table.setItem(row, 1, QTableWidgetItem(str(op["operation_type"]).replace("_", " ").title()))
            self.table.setItem(row, 2, QTableWidgetItem(str(op["supplier_name"] or "-")))
            self.table.setItem(row, 3, QTableWidgetItem(str(op["category_url"] or "-")))
            self.table.setItem(row, 4, QTableWidgetItem(str(op["items_processed"])))
            self.table.setItem(row, 5, QTableWidgetItem(str(op["items_succeeded"])))
            self.table.setItem(row, 6, QTableWidgetItem(str(op["items_failed"])))

            status_item = QTableWidgetItem(str(op["status"]).replace("_", " ").title())
            if op["status"] == "completed":
                status_item.setForeground(Qt.darkGreen)
            elif op["status"] == "stopped_early":
                status_item.setForeground(Qt.blue)
            elif op["status"] == "failed":
                status_item.setForeground(Qt.red)
            self.table.setItem(row, 7, status_item)

    def _get_export_data(self) -> Tuple[List[str], List[List[Any]], str]:
        dataset_name = self.dataset_combo.currentText()
        if dataset_name == "Tracked Products":
            products = db_manager.list_tracked_products(status="all")
            headers = ["ID", "Woo_ID", "Woo_SKU", "Title", "Supplier", "Supplier_URL", "Supplier_SKU", "Supplier_Ref", "Supplier_Price", "Pixatech_Price", "Availability", "Last_Scan"]
            rows = [
                [p.id, p.woo_product_id, p.woo_sku, p.title, p.supplier_name, p.supplier_product_url, p.supplier_sku, p.supplier_reference, p.last_supplier_price, p.last_pixatech_price, p.last_availability, p.last_scan_date]
                for p in products
            ]
            slug = "tracked_products"
        elif dataset_name == "Operation Logs":
            ops = db_manager.list_recent_operations(limit=500)
            headers = ["ID", "Operation_ID", "Type", "Supplier", "Category_URL", "Processed", "Succeeded", "Failed", "Status", "Stop_Reason", "Created_At"]
            rows = [
                [o["id"], o["operation_id"], o["operation_type"], o["supplier_name"], o["category_url"], o["items_processed"], o["items_succeeded"], o["items_failed"], o["status"], o["stop_reason"], o["created_at"]]
                for o in ops
            ]
            slug = "operation_logs"
        else:
            items = db_manager.list_review_queue(status="all")
            headers = ["ID", "Title", "Supplier", "URL", "SKU", "Ref", "Price", "Reason", "Status", "Created_At"]
            rows = [
                [i.id, i.product_title, i.supplier_name, i.supplier_product_url, i.supplier_sku, i.supplier_reference, i.supplier_price, i.reason, i.status, i.created_at]
                for i in items
            ]
            slug = "review_queue"

        return headers, rows, slug

    def export_csv(self):
        headers, rows, slug = self._get_export_data()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{slug}_{timestamp}.csv"
        filepath = os.path.join(EXPORTS_DIR, filename)

        try:
            with open(filepath, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(headers)
                writer.writerows(rows)

            logger.info(f"Exported CSV report to {filepath}")
            QMessageBox.information(self, "Export Successful", f"Dataset exported successfully:\n{filepath}")
        except Exception as e:
            logger.error(f"Failed exporting CSV: {e}")
            QMessageBox.critical(self, "Export Failed", f"Failed exporting CSV:\n{e}")

    def export_xlsx(self):
        headers, rows, slug = self._get_export_data()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{slug}_{timestamp}.xlsx"
        filepath = os.path.join(EXPORTS_DIR, filename)

        try:
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = slug[:30]

            ws.append(headers)
            for r in rows:
                ws.append(r)

            wb.save(filepath)
            logger.info(f"Exported Excel report to {filepath}")
            QMessageBox.information(self, "Export Successful", f"Excel report generated successfully:\n{filepath}")
        except Exception as e:
            logger.error(f"Failed exporting Excel report: {e}")
            QMessageBox.critical(self, "Export Failed", f"Failed exporting Excel report:\n{e}")
