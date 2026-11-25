"""
Dashboard Page for PixelTech Scanner Personal Edition.
Displays real live statistics and recent operations from SQLite with dark theme styling.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QFrame
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from database.database_manager import db_manager
from app.widgets.stat_card import StatCard
from app.styles.icons import get_icon
from app.styles.theme import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_DANGER,
    COLOR_WARNING, COLOR_CYAN, COLOR_PURPLE,
    COLOR_TEXT_PRIMARY, COLOR_TEXT_MUTED
)


class DashboardPage(QWidget):
    """Real database-backed dashboard with high-contrast dark theme."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
        self.refresh_data()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(18)

        # Header
        header_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("Dashboard Overview")
        title.setProperty("class", "pageHeaderTitle")
        subtitle = QLabel("Live operational statistics and recent import/update activities.")
        subtitle.setProperty("class", "pageHeaderSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header_layout.addLayout(title_box)

        header_layout.addStretch()

        self.refresh_btn = QPushButton(" Refresh")
        self.refresh_btn.setIcon(get_icon("refresh", color=COLOR_TEXT_PRIMARY, size=14))
        self.refresh_btn.setProperty("class", "secondaryBtn")
        self.refresh_btn.clicked.connect(self.refresh_data)
        header_layout.addWidget(self.refresh_btn)

        layout.addLayout(header_layout)

        # Stat Cards Grid Row 1
        cards_row1 = QHBoxLayout()
        cards_row1.setSpacing(14)
        self.card_tracked = StatCard("Tracked Products", "0", "Monitored in database", COLOR_PRIMARY, "tracked")
        self.card_imported = StatCard("Imported to Store", "0", "WooCommerce linked", COLOR_SUCCESS, "store")
        self.card_in_stock = StatCard("In Stock", "0", "Currently available", COLOR_SUCCESS, "check-circle")
        self.card_out_of_stock = StatCard("Out of Stock", "0", "Rupture de stock", COLOR_DANGER, "x-circle")
        cards_row1.addWidget(self.card_tracked)
        cards_row1.addWidget(self.card_imported)
        cards_row1.addWidget(self.card_in_stock)
        cards_row1.addWidget(self.card_out_of_stock)
        layout.addLayout(cards_row1)

        # Stat Cards Grid Row 2
        cards_row2 = QHBoxLayout()
        cards_row2.setSpacing(14)
        self.card_review = StatCard("Review Queue", "0", "Requires manual review", COLOR_WARNING, "review")
        self.card_changes = StatCard("Price Changes", "0", "Detected in snapshots", COLOR_PURPLE, "dollar-sign")
        self.card_last_scan = StatCard("Last Scan", "Never", "Most recent scan", COLOR_CYAN, "clock")
        self.card_errors = StatCard("Recent Errors", "0", "Failed operations", COLOR_DANGER, "alert-triangle")
        cards_row2.addWidget(self.card_review)
        cards_row2.addWidget(self.card_changes)
        cards_row2.addWidget(self.card_last_scan)
        cards_row2.addWidget(self.card_errors)
        layout.addLayout(cards_row2)

        # Recent Operations Table Frame
        table_frame = QFrame()
        table_frame.setProperty("class", "contentCard")
        tf_layout = QVBoxLayout(table_frame)
        tf_layout.setContentsMargins(18, 16, 18, 16)
        tf_layout.setSpacing(12)

        tf_header = QLabel("Recent Scanner Operations")
        tf_header.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {COLOR_TEXT_PRIMARY};")
        tf_layout.addWidget(tf_header)

        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "Operation ID", "Type", "Supplier", "Processed", "Succeeded", "Failed", "Status"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        tf_layout.addWidget(self.table)

        layout.addWidget(table_frame, 1)

    def refresh_data(self):
        """Loads live metrics and recent operations from SQLite."""
        stats = db_manager.get_dashboard_statistics()

        self.card_tracked.set_value(str(stats["total_tracked"]))
        self.card_imported.set_value(str(stats["total_imported"]))
        self.card_in_stock.set_value(str(stats["in_stock"]))
        self.card_out_of_stock.set_value(str(stats["out_of_stock"]))
        self.card_review.set_value(str(stats["pending_review"]))
        self.card_changes.set_value(str(stats["price_changes"]))
        self.card_last_scan.set_value(str(stats["last_scan"]).replace("T", " ")[:16] if stats["last_scan"] != "Never" else "Never")
        self.card_errors.set_value(str(stats["recent_errors"]))

        # Populate Operations Table
        operations = db_manager.list_recent_operations(limit=15)
        self.table.setRowCount(len(operations))

        for row, op in enumerate(operations):
            self.table.setItem(row, 0, QTableWidgetItem(str(op["operation_id"])))
            self.table.setItem(row, 1, QTableWidgetItem(str(op["operation_type"]).replace("_", " ").title()))
            self.table.setItem(row, 2, QTableWidgetItem(str(op["supplier_name"] or "-")))
            self.table.setItem(row, 3, QTableWidgetItem(str(op["items_processed"])))
            self.table.setItem(row, 4, QTableWidgetItem(str(op["items_succeeded"])))
            self.table.setItem(row, 5, QTableWidgetItem(str(op["items_failed"])))

            status_item = QTableWidgetItem(str(op["status"]).replace("_", " ").title())
            if op["status"] == "completed":
                status_item.setForeground(QColor(COLOR_SUCCESS))
            elif op["status"] == "stopped_early":
                status_item.setForeground(QColor(COLOR_CYAN))
            elif op["status"] == "failed":
                status_item.setForeground(QColor(COLOR_DANGER))
            self.table.setItem(row, 6, status_item)
