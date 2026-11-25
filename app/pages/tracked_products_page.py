"""
Tracked Products Page for PixelTech Scanner.
Search, filter, inspect, and monitor all tracked products stored in SQLite.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QDialog, QTextEdit
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from database.database_manager import db_manager
from database.models import TrackedProduct
from app.styles.icons import get_icon
from app.styles.theme import COLOR_SUCCESS, COLOR_DANGER, COLOR_TEXT_PRIMARY


class TrackedProductsPage(QWidget):
    """View and manage all tracked products in the SQLite database."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.products = []
        self.init_ui()
        self.load_products()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        # Header
        title_box = QVBoxLayout()
        title = QLabel("Tracked Products Catalog")
        title.setProperty("class", "pageHeaderTitle")
        subtitle = QLabel("Browse all products imported into WooCommerce and monitored in the SQLite database.")
        subtitle.setProperty("class", "pageHeaderSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        layout.addLayout(title_box)

        # Filter bar
        filter_bar = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search by title, SKU, or supplier reference...")
        self.search_edit.textChanged.connect(self.filter_table)
        filter_bar.addWidget(self.search_edit, 3)

        self.sup_filter = QComboBox()
        self.sup_filter.addItems(["All Suppliers", "SupplierA", "SupplierB"])
        self.sup_filter.currentIndexChanged.connect(self.load_products)
        filter_bar.addWidget(self.sup_filter, 1)

        self.stock_filter = QComboBox()
        self.stock_filter.addItems(["All Stock Statuses", "In Stock Only", "Out of Stock Only"])
        self.stock_filter.currentIndexChanged.connect(self.filter_table)
        filter_bar.addWidget(self.stock_filter, 1)

        self.btn_refresh = QPushButton(" Refresh")
        self.btn_refresh.setIcon(get_icon("refresh", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_refresh.setProperty("class", "secondaryBtn")
        self.btn_refresh.clicked.connect(self.load_products)
        filter_bar.addWidget(self.btn_refresh)

        layout.addLayout(filter_bar)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(9)
        self.table.setHorizontalHeaderLabels([
            "ID", "Title", "Woo ID", "SKU", "Supplier", "Reference",
            "Supplier Price", "Pixatech Price", "Availability"
        ])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.itemDoubleClicked.connect(self.show_product_history)
        layout.addWidget(self.table, 1)

        # Footer action buttons
        footer_row = QHBoxLayout()
        self.lbl_count = QLabel("Total: 0 products")
        self.lbl_count.setStyleSheet("color: #64748B; font-weight: 600;")
        footer_row.addWidget(self.lbl_count)

        footer_row.addStretch()

        self.btn_view_history = QPushButton(" View Product History")
        self.btn_view_history.setIcon(get_icon("history", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_view_history.setProperty("class", "secondaryBtn")
        self.btn_view_history.clicked.connect(self.show_product_history)
        footer_row.addWidget(self.btn_view_history)

        layout.addLayout(footer_row)

    def load_products(self):
        sup_text = self.sup_filter.currentText()
        sup_name = None if sup_text == "All Suppliers" else sup_text

        self.products = db_manager.list_tracked_products(supplier_name=sup_name, status="all")
        self.filter_table()

    def filter_table(self):
        query = self.search_edit.text().strip().lower()
        stock_filter = self.stock_filter.currentText()

        filtered = []
        for p in self.products:
            # Query match
            q_match = (
                not query or
                query in p.title.lower() or
                (p.woo_sku and query in p.woo_sku.lower()) or
                (p.supplier_reference and query in p.supplier_reference.lower())
            )
            # Stock filter match
            s_match = True
            if stock_filter == "In Stock Only" and p.last_availability != "in_stock":
                s_match = False
            elif stock_filter == "Out of Stock Only" and p.last_availability != "out_of_stock":
                s_match = False

            if q_match and s_match:
                filtered.append(p)

        self.lbl_count.setText(f"Showing {len(filtered)} of {len(self.products)} tracked products")
        self.table.setRowCount(len(filtered))

        for row, p in enumerate(filtered):
            self.table.setItem(row, 0, QTableWidgetItem(str(p.id)))
            self.table.setItem(row, 1, QTableWidgetItem(p.title))
            self.table.setItem(row, 2, QTableWidgetItem(str(p.woo_product_id or "-")))
            self.table.setItem(row, 3, QTableWidgetItem(p.woo_sku or "-"))
            self.table.setItem(row, 4, QTableWidgetItem(p.supplier_name))
            self.table.setItem(row, 5, QTableWidgetItem(p.supplier_reference or "-"))

            sup_price_str = f"{p.last_supplier_price:.2f} MAD" if p.last_supplier_price else "-"
            self.table.setItem(row, 6, QTableWidgetItem(sup_price_str))

            pix_price_str = f"{p.last_pixatech_price:.2f} MAD" if p.last_pixatech_price else "-"
            self.table.setItem(row, 7, QTableWidgetItem(pix_price_str))

            avail_item = QTableWidgetItem((p.last_availability or "unknown").replace("_", " ").title())
            if p.last_availability == "in_stock":
                avail_item.setForeground(QColor(COLOR_SUCCESS))
            elif p.last_availability == "out_of_stock":
                avail_item.setForeground(QColor(COLOR_DANGER))
            self.table.setItem(row, 8, avail_item)

    def show_product_history(self):
        curr_row = self.table.currentRow()
        if curr_row < 0:
            QMessageBox.information(self, "Select Product", "Please select a product row to view its historical snapshots.")
            return

        prod_id_item = self.table.item(curr_row, 0)
        if not prod_id_item:
            return

        prod_id = int(prod_id_item.text())
        history = db_manager.get_history_for_product(prod_id, limit=50)

        # Modal history dialog
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Historical Snapshots for Product #{prod_id}")
        dlg.resize(750, 420)
        d_layout = QVBoxLayout(dlg)

        hist_table = QTableWidget()
        hist_table.setColumnCount(6)
        hist_table.setHorizontalHeaderLabels([
            "Timestamp", "Supplier Price", "Pixatech Price", "Availability", "Result", "Rule Used"
        ])
        hist_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        hist_table.setRowCount(len(history))

        for r, h in enumerate(history):
            hist_table.setItem(r, 0, QTableWidgetItem(str(h["verification_timestamp"]).replace("T", " ")[:19]))
            hist_table.setItem(r, 1, QTableWidgetItem(f"{h['supplier_price']:.2f} MAD" if h.get("supplier_price") else "-"))
            hist_table.setItem(r, 2, QTableWidgetItem(f"{h['pixatech_price']:.2f} MAD" if h.get("pixatech_price") else "-"))
            hist_table.setItem(r, 3, QTableWidgetItem(str(h.get("availability") or "-")))
            hist_table.setItem(r, 4, QTableWidgetItem(str(h.get("scan_result") or "-")))
            hist_table.setItem(r, 5, QTableWidgetItem(str(h.get("price_rule_used") or "-")))

        d_layout.addWidget(hist_table)
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(dlg.accept)
        d_layout.addWidget(btn_close)
        dlg.exec()
