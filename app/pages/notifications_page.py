"""
Notifications and Operational Feed Page for PixelTech Scanner.
Provides real-time visibility into scanner runs, alerts, warnings, and system logs.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QComboBox,
    QLineEdit, QFrame
)
from PySide6.QtCore import Qt
from app.styles.theme import (
    COLOR_BG_CARD, COLOR_BORDER, COLOR_TEXT_PRIMARY,
    COLOR_TEXT_MUTED, COLOR_PRIMARY
)
from app.styles.icons import get_icon
from app.widgets.badge import StatusBadge
from database.database_manager import db_manager


class NotificationsPage(QWidget):
    """Operational feed and notifications page."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.operations = []
        self.init_ui()
        self.load_notifications()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        # Header
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("Operational Feed & Notifications")
        title.setProperty("class", "pageHeaderTitle")
        subtitle = QLabel("Track recent scanner activities, critical warnings, and operational events.")
        subtitle.setProperty("class", "pageHeaderSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)

        header.addStretch()

        self.btn_refresh = QPushButton(" Refresh Feed")
        self.btn_refresh.setIcon(get_icon("refresh", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_refresh.setProperty("class", "secondaryBtn")
        self.btn_refresh.clicked.connect(self.load_notifications)
        header.addWidget(self.btn_refresh)

        layout.addLayout(header)

        # Filter and Search Bar
        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(10)

        self.filter_combo = QComboBox()
        self.filter_combo.addItems(["All Notifications", "Completed", "Errors & Warnings", "In Progress"])
        self.filter_combo.currentIndexChanged.connect(self.apply_filter)
        filter_bar.addWidget(self.filter_combo)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search by Operation ID, supplier, or error details...")
        self.search_edit.textChanged.connect(self.apply_filter)
        filter_bar.addWidget(self.search_edit, 1)

        layout.addLayout(filter_bar)

        # Feed Table
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "Timestamp", "Type", "Supplier", "Processed / Succeeded", "Status", "Operation ID", "Details / Reason"
        ])
        self.table.horizontalHeader().setSectionResizeMode(6, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table, 1)

    def load_notifications(self):
        """Load recent operations from database."""
        self.operations = db_manager.list_recent_operations(limit=200)
        self.apply_filter()

    def apply_filter(self):
        filter_mode = self.filter_combo.currentText()
        query = self.search_edit.text().strip().lower()

        filtered = []
        for op in self.operations:
            op_status = str(op.get("status", "")).lower()

            # Status filter
            if filter_mode == "Completed" and op_status != "completed":
                continue
            elif filter_mode == "Errors & Warnings" and op_status not in ("failed", "stopped_early", "error"):
                continue
            elif filter_mode == "In Progress" and op_status != "in_progress":
                continue

            # Text search filter
            if query:
                combined = f"{op.get('operation_id', '')} {op.get('supplier_name', '')} {op.get('stop_reason', '')} {op.get('details', '')}".lower()
                if query not in combined:
                    continue

            filtered.append(op)

        self.table.setRowCount(len(filtered))
        for row, op in enumerate(filtered):
            # Timestamp
            ts = op.get("created_at", "")[:19].replace("T", " ")
            self.table.setItem(row, 0, QTableWidgetItem(ts))

            # Type
            op_type = str(op.get("operation_type", "")).replace("_", " ").title()
            self.table.setItem(row, 1, QTableWidgetItem(op_type))

            # Supplier
            supplier = op.get("supplier_name") or "-"
            self.table.setItem(row, 2, QTableWidgetItem(supplier))

            # Counts
            proc = op.get("items_processed", 0)
            succ = op.get("items_succeeded", 0)
            fail = op.get("items_failed", 0)
            counts_str = f"{proc} ({succ} ok, {fail} err)"
            self.table.setItem(row, 3, QTableWidgetItem(counts_str))

            # Status Cell
            status_str = str(op.get("status", "unknown")).upper()
            status_item = QTableWidgetItem(status_str)
            if "COMPLETE" in status_str:
                status_item.setForeground(Qt.green)
            elif "FAIL" in status_str or "ERR" in status_str:
                status_item.setForeground(Qt.red)
            elif "STOP" in status_str:
                status_item.setForeground(Qt.yellow)
            self.table.setItem(row, 4, status_item)

            # Op ID
            self.table.setItem(row, 5, QTableWidgetItem(str(op.get("operation_id", ""))))

            # Details
            details = op.get("stop_reason") or op.get("details") or "-"
            self.table.setItem(row, 6, QTableWidgetItem(str(details)))
