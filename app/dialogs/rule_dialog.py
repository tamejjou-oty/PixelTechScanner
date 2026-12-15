"""
Category Pricing Rule Dialog for adding or editing rules.
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QDoubleSpinBox, QCheckBox, QPushButton, QMessageBox
)
from typing import Optional
from database.models import CategoryPricingRule
from database.database_manager import db_manager
from app.styles.icons import get_icon
from app.styles.theme import COLOR_TEXT_PRIMARY


class CategoryRuleDialog(QDialog):
    """Dialog to create or edit a category pricing rule."""

    def __init__(self, rule: Optional[CategoryPricingRule] = None, parent=None):
        super().__init__(parent)
        self.rule = rule
        self.setWindowTitle("Edit Pricing Rule" if rule else "Add Category Pricing Rule")
        self.resize(560, 360)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Supplier
        layout.addWidget(QLabel("Supplier:"))
        self.supplier_combo = QComboBox()
        self.supplier_combo.addItems(["SupplierA", "SupplierB"])
        if self.rule:
            self.supplier_combo.setCurrentText(self.rule.supplier_name)
        layout.addWidget(self.supplier_combo)

        # Supplier Category URL
        layout.addWidget(QLabel("Supplier Category URL:"))
        self.sup_url_edit = QLineEdit()
        self.sup_url_edit.setPlaceholderText("https://suppliera.example/product-category/...")
        if self.rule:
            self.sup_url_edit.setText(self.rule.supplier_category_url)
        layout.addWidget(self.sup_url_edit)

        # YourBrand Category URL
        layout.addWidget(QLabel("YourBrand Category URL:"))
        self.pixa_url_edit = QLineEdit()
        self.pixa_url_edit.setPlaceholderText("https://yourstore.example/product-category/...")
        if self.rule:
            self.pixa_url_edit.setText(self.rule.shop_category_url)
        layout.addWidget(self.pixa_url_edit)

        # Mode and Margin Row
        mode_margin_row = QHBoxLayout()
        mode_box = QVBoxLayout()
        mode_box.addWidget(QLabel("Pricing Mode:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("Fixed MAD Margin", "fixed")
        self.mode_combo.addItem("Percentage Margin (%)", "percentage")
        if self.rule and self.rule.pricing_mode == "percentage":
            self.mode_combo.setCurrentIndex(1)
        mode_box.addWidget(self.mode_combo)
        mode_margin_row.addLayout(mode_box)

        margin_box = QVBoxLayout()
        margin_box.addWidget(QLabel("Margin Value:"))
        self.margin_spin = QDoubleSpinBox()
        self.margin_spin.setRange(0.0, 10000.0)
        self.margin_spin.setDecimals(2)
        self.margin_spin.setValue(self.rule.margin_value if self.rule else 50.0)
        margin_box.addWidget(self.margin_spin)
        mode_margin_row.addLayout(margin_box)

        layout.addLayout(mode_margin_row)

        # Checkboxes
        self.chk_stock_order = QCheckBox("Stock Ordering Optimization Validated (En stock first, Rupture second)")
        self.chk_stock_order.setChecked(self.rule.stock_ordering_validated if self.rule else True)
        layout.addWidget(self.chk_stock_order)

        self.chk_active = QCheckBox("Rule is Active")
        self.chk_active.setChecked(self.rule.is_active if self.rule else True)
        layout.addWidget(self.chk_active)

        layout.addStretch()

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        btn_cancel = QPushButton(" Cancel")
        btn_cancel.setIcon(get_icon("x", color=COLOR_TEXT_PRIMARY, size=14))
        btn_cancel.setProperty("class", "secondaryBtn")
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel)

        btn_save = QPushButton(" Save Rule")
        btn_save.setIcon(get_icon("check", color="#FFFFFF", size=14))
        btn_save.setProperty("class", "primaryBtn")
        btn_save.clicked.connect(self.save_rule)
        btn_row.addWidget(btn_save)

        layout.addLayout(btn_row)

    def save_rule(self):
        sup_url = self.sup_url_edit.text().strip()
        pixa_url = self.pixa_url_edit.text().strip()

        if not sup_url or not pixa_url:
            QMessageBox.warning(self, "Validation Error", "Supplier Category URL and YourBrand Category URL are required.")
            return

        rule_to_save = self.rule or CategoryPricingRule()
        rule_to_save.supplier_name = self.supplier_combo.currentText()
        rule_to_save.supplier_category_url = sup_url
        rule_to_save.shop_category_url = pixa_url
        rule_to_save.pricing_mode = self.mode_combo.currentData()
        rule_to_save.margin_value = self.margin_spin.value()
        rule_to_save.stock_ordering_validated = self.chk_stock_order.isChecked()
        rule_to_save.is_active = self.chk_active.isChecked()

        db_manager.save_pricing_rule(rule_to_save)
        self.accept()
