"""
Category & Pricing Rules Page for PixelTech Scanner.
Manage supplier-to-Pixatech category mappings, specific pricing rules, and stock ordering validation flags.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from database.database_manager import db_manager
from database.models import CategoryPricingRule
from app.dialogs.rule_dialog import CategoryRuleDialog
from app.styles.icons import get_icon
from app.styles.theme import COLOR_SUCCESS, COLOR_TEXT_MUTED, COLOR_TEXT_PRIMARY


class CategoryRulesPage(QWidget):
    """View and manage category pricing rules."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rules = []
        self.init_ui()
        self.load_rules()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        # Header
        title_box = QVBoxLayout()
        title = QLabel("Category Mappings & Pricing Rules")
        title.setProperty("class", "pageHeaderTitle")
        subtitle = QLabel("Configure category-specific margins (Fixed MAD or Percentage) and stock ordering flags.")
        subtitle.setProperty("class", "pageHeaderSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        layout.addLayout(title_box)

        # Action Buttons Row
        btn_row = QHBoxLayout()
        self.lbl_info = QLabel("Existing Category & Pricing Rules:")
        self.lbl_info.setStyleSheet(f"font-weight: 600; color: {COLOR_TEXT_PRIMARY};")
        btn_row.addWidget(self.lbl_info)

        btn_row.addStretch()

        self.btn_refresh = QPushButton(" Refresh")
        self.btn_refresh.setIcon(get_icon("refresh", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_refresh.setProperty("class", "secondaryBtn")
        self.btn_refresh.clicked.connect(self.load_rules)
        btn_row.addWidget(self.btn_refresh)

        self.btn_add = QPushButton(" Add Category Rule")
        self.btn_add.setIcon(get_icon("plus", color="#FFFFFF", size=14))
        self.btn_add.setProperty("class", "primaryBtn")
        self.btn_add.clicked.connect(self.add_rule)
        btn_row.addWidget(self.btn_add)

        layout.addLayout(btn_row)

        # Rules Table
        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "ID", "Supplier", "Supplier Category URL", "Pixatech Destination URL",
            "Mode", "Margin", "Stock Optimization", "Active"
        ])
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.itemDoubleClicked.connect(self.edit_selected_rule)
        layout.addWidget(self.table, 1)

        # Footer
        footer_row = QHBoxLayout()
        self.btn_edit = QPushButton(" Edit Rule")
        self.btn_edit.setIcon(get_icon("edit", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_edit.setProperty("class", "secondaryBtn")
        self.btn_edit.clicked.connect(self.edit_selected_rule)
        footer_row.addWidget(self.btn_edit)

        footer_row.addStretch()
        layout.addLayout(footer_row)

    def load_rules(self):
        self.rules = db_manager.list_pricing_rules()
        self.table.setRowCount(len(self.rules))

        for row, r in enumerate(self.rules):
            self.table.setItem(row, 0, QTableWidgetItem(str(r.id)))
            self.table.setItem(row, 1, QTableWidgetItem(r.supplier_name))
            self.table.setItem(row, 2, QTableWidgetItem(r.supplier_category_url))
            self.table.setItem(row, 3, QTableWidgetItem(r.pixatech_category_url))

            mode_str = "Fixed MAD" if r.pricing_mode == "fixed" else "Percentage (%)"
            self.table.setItem(row, 4, QTableWidgetItem(mode_str))

            margin_str = f"+{r.margin_value:.2f} MAD" if r.pricing_mode == "fixed" else f"+{r.margin_value:.1f}%"
            self.table.setItem(row, 5, QTableWidgetItem(margin_str))

            stock_opt = "Validated" if r.stock_ordering_validated else "Complete Scan"
            self.table.setItem(row, 6, QTableWidgetItem(stock_opt))

            active_item = QTableWidgetItem("Active" if r.is_active else "Disabled")
            active_item.setForeground(QColor(COLOR_SUCCESS) if r.is_active else QColor(COLOR_TEXT_MUTED))
            self.table.setItem(row, 7, active_item)

    def add_rule(self):
        dialog = CategoryRuleDialog(rule=None, parent=self)
        if dialog.exec():
            self.load_rules()

    def edit_selected_rule(self):
        curr_row = self.table.currentRow()
        if 0 <= curr_row < len(self.rules):
            dialog = CategoryRuleDialog(rule=self.rules[curr_row], parent=self)
            if dialog.exec():
                self.load_rules()
        else:
            QMessageBox.information(self, "Select Rule", "Please select a rule to edit.")
