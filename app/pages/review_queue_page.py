"""
Review Queue Page for PixelTech Scanner.
Centralized resolution dashboard for ambiguous products, missing SKUs,
duplicate warnings, and extraction exceptions.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox,
    QDialog, QTextEdit
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from database.database_manager import db_manager
from database.models import ReviewQueueItem
from app.styles.icons import get_icon
from app.styles.theme import (
    COLOR_WARNING, COLOR_SUCCESS, COLOR_DANGER,
    COLOR_TEXT_PRIMARY, COLOR_TEXT_MUTED
)


class ReviewQueuePage(QWidget):
    """View and resolve pending items in the review queue."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.items = []
        self.init_ui()
        self.load_queue()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        # Header
        title_box = QVBoxLayout()
        title = QLabel("Review Queue")
        title.setProperty("class", "pageHeaderTitle")
        subtitle = QLabel("Centralized queue of products requiring manual validation before import or update.")
        subtitle.setProperty("class", "pageHeaderSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        layout.addLayout(title_box)

        # Action Bar
        act_row = QHBoxLayout()
        self.lbl_pending = QLabel("Pending Review Items: 0")
        self.lbl_pending.setStyleSheet(f"font-weight: 700; color: {COLOR_WARNING};")
        act_row.addWidget(self.lbl_pending)

        act_row.addStretch()

        self.btn_refresh = QPushButton(" Refresh Queue")
        self.btn_refresh.setIcon(get_icon("refresh", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_refresh.setProperty("class", "secondaryBtn")
        self.btn_refresh.clicked.connect(self.load_queue)
        act_row.addWidget(self.btn_refresh)

        layout.addLayout(act_row)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "ID", "Product Title", "Supplier", "SKU / Reference", "Supplier Price",
            "Reason", "Status", "Created At"
        ])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.itemDoubleClicked.connect(self.inspect_selected_item)
        layout.addWidget(self.table, 1)

        # Footer Buttons
        footer_row = QHBoxLayout()
        self.btn_inspect = QPushButton(" Inspect Details")
        self.btn_inspect.setIcon(get_icon("eye", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_inspect.setProperty("class", "secondaryBtn")
        self.btn_inspect.clicked.connect(self.inspect_selected_item)
        footer_row.addWidget(self.btn_inspect)

        self.btn_resolve = QPushButton(" Mark as Resolved")
        self.btn_resolve.setIcon(get_icon("check", color="#FFFFFF", size=14))
        self.btn_resolve.setProperty("class", "successBtn")
        self.btn_resolve.clicked.connect(lambda: self.set_item_status("resolved"))
        footer_row.addWidget(self.btn_resolve)

        self.btn_reject = QPushButton(" Reject & Dismiss")
        self.btn_reject.setIcon(get_icon("x", color="#FFFFFF", size=14))
        self.btn_reject.setProperty("class", "dangerBtn")
        self.btn_reject.clicked.connect(lambda: self.set_item_status("rejected"))
        footer_row.addWidget(self.btn_reject)

        footer_row.addStretch()
        layout.addLayout(footer_row)

    def load_queue(self):
        self.items = db_manager.list_review_queue(status="all")
        pending_count = len([i for i in self.items if i.status == "pending"])
        self.lbl_pending.setText(f"Pending Review Items: {pending_count}")

        self.table.setRowCount(len(self.items))
        for row, item in enumerate(self.items):
            self.table.setItem(row, 0, QTableWidgetItem(str(item.id)))
            self.table.setItem(row, 1, QTableWidgetItem(item.product_title))
            self.table.setItem(row, 2, QTableWidgetItem(item.supplier_name))

            ref = item.supplier_reference or item.supplier_sku or "-"
            self.table.setItem(row, 3, QTableWidgetItem(ref))

            price_str = f"{item.supplier_price:.2f} MAD" if item.supplier_price else "-"
            self.table.setItem(row, 4, QTableWidgetItem(price_str))

            self.table.setItem(row, 5, QTableWidgetItem(item.reason.replace("_", " ").title()))

            status_item = QTableWidgetItem(item.status.title())
            if item.status == "pending":
                status_item.setForeground(QColor(COLOR_WARNING))
            elif item.status in ["resolved", "approved"]:
                status_item.setForeground(QColor(COLOR_SUCCESS))
            elif item.status == "rejected":
                status_item.setForeground(QColor(COLOR_DANGER))
            self.table.setItem(row, 6, status_item)

            self.table.setItem(row, 7, QTableWidgetItem(str(item.created_at).replace("T", " ")[:16]))

    def inspect_selected_item(self):
        curr = self.table.currentRow()
        if 0 <= curr < len(self.items):
            item = self.items[curr]
            dlg = QDialog(self)
            dlg.setWindowTitle(f"Review Details: {item.product_title[:40]}")
            dlg.resize(650, 400)
            d_layout = QVBoxLayout(dlg)

            details_box = QTextEdit()
            details_box.setReadOnly(True)
            text = f"""
            <h3>{item.product_title}</h3>
            <b>Supplier:</b> {item.supplier_name}<br>
            <b>URL:</b> <a href="{item.supplier_product_url}">{item.supplier_product_url}</a><br>
            <b>SKU / Reference:</b> {item.supplier_sku or item.supplier_reference or 'Missing'}<br>
            <b>Supplier Price:</b> {item.supplier_price or 'N/A'} MAD<br>
            <b>Reason:</b> {item.reason}<br>
            <b>Status:</b> {item.status}<br>
            <hr>
            <b>Details / Diagnostic Logs:</b><br>
            <pre>{item.details or 'No extra details recorded.'}</pre>
            """
            details_box.setHtml(text)
            d_layout.addWidget(details_box)

            b_close = QPushButton("Close")
            b_close.clicked.connect(dlg.accept)
            d_layout.addWidget(b_close)
            dlg.exec()
        else:
            QMessageBox.information(self, "Select Item", "Please select an item from the review queue.")

    def set_item_status(self, new_status: str):
        curr = self.table.currentRow()
        if 0 <= curr < len(self.items):
            item = self.items[curr]
            db_manager.resolve_review_item(item.id, new_status=new_status)
            self.load_queue()
        else:
            QMessageBox.information(self, "Select Item", "Please select an item to change its status.")
