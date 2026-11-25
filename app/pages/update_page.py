"""
Update Products Page for PixelTech Scanner.
Dedicated, independent workspace for monitoring existing tracked products, verifying
supplier prices and availability, reviewing differences, and applying controlled price and stock updates.
Never imports new products or deletes existing products.
"""

from typing import List, Dict, Any, Optional
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QProgressBar, QMessageBox, QFrame, QCheckBox
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QBrush

from core.update_engine import update_engine, format_stock_display
from database.database_manager import db_manager
from app.widgets.async_worker import WorkerThread
from core.logging_manager import logger
from app.styles.icons import get_icon
from app.styles.theme import COLOR_TEXT_PRIMARY


class UpdatePage(QWidget):
    """Dedicated Update Products monitoring and review workspace."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.verified_items: List[Dict[str, Any]] = []
        self.worker: Optional[WorkerThread] = None
        self._updating_table: bool = False
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        # 1. Header
        title_box = QVBoxLayout()
        title = QLabel("Update Tracked Products")
        title.setProperty("class", "pageHeaderTitle")
        subtitle = QLabel("Verify live supplier prices and stock against WooCommerce and apply synchronized updates.")
        subtitle.setProperty("class", "pageHeaderSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        layout.addLayout(title_box)

        # 2. Filter & Trigger Card
        cfg_frame = QFrame()
        cfg_frame.setProperty("class", "contentCard")
        cf_layout = QVBoxLayout(cfg_frame)
        cf_layout.setSpacing(10)

        row1 = QHBoxLayout()
        sup_box = QVBoxLayout()
        sup_box.addWidget(QLabel("Supplier Filter:"))
        self.sup_combo = QComboBox()
        self.sup_combo.addItems(["All Suppliers", "SupplierA", "SupplierB"])
        sup_box.addWidget(self.sup_combo)
        row1.addLayout(sup_box, 1)

        cat_box = QVBoxLayout()
        cat_box.addWidget(QLabel("Category URL Filter (Optional):"))
        self.cat_url_edit = QLineEdit()
        self.cat_url_edit.setPlaceholderText("Filter by category URL or leave blank to check all tracked products")
        cat_box.addWidget(self.cat_url_edit)
        row1.addLayout(cat_box, 3)

        cf_layout.addLayout(row1)

        # Row 2: Verification Action Buttons
        row2 = QHBoxLayout()
        self.lbl_tracked_count = QLabel("Tracked products ready for verification: 0")
        self.lbl_tracked_count.setStyleSheet("color: #64748B; font-weight: 600;")
        row2.addWidget(self.lbl_tracked_count)

        row2.addStretch()

        self.btn_load = QPushButton(" Load Tracked Products")
        self.btn_load.setIcon(get_icon("database", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_load.setProperty("class", "secondaryBtn")
        self.btn_load.clicked.connect(self.load_tracked)
        row2.addWidget(self.btn_load)

        self.btn_verify = QPushButton(" Verify Live Prices & Stock")
        self.btn_verify.setIcon(get_icon("activity", color="#FFFFFF", size=14))
        self.btn_verify.setProperty("class", "primaryBtn")
        self.btn_verify.clicked.connect(self.start_verification)
        row2.addWidget(self.btn_verify)

        cf_layout.addLayout(row2)
        layout.addWidget(cfg_frame)

        # 3. Progress Section
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet("color: #64748B; font-size: 12px;")
        layout.addWidget(self.status_lbl)

        # 4. Action Buttons Row
        act_row = QHBoxLayout()
        self.btn_select_changes = QPushButton("Select Products Requiring Updates")
        self.btn_select_changes.setProperty("class", "secondaryBtn")
        self.btn_select_changes.clicked.connect(self.select_changes_only)
        act_row.addWidget(self.btn_select_changes)

        self.btn_select_all = QPushButton("Select All")
        self.btn_select_all.setProperty("class", "secondaryBtn")
        self.btn_select_all.clicked.connect(lambda: self.set_all_selection(True))
        act_row.addWidget(self.btn_select_all)

        self.btn_clear_sel = QPushButton("Deselect All")
        self.btn_clear_sel.setProperty("class", "secondaryBtn")
        self.btn_clear_sel.clicked.connect(lambda: self.set_all_selection(False))
        act_row.addWidget(self.btn_clear_sel)

        act_row.addStretch()

        self.btn_apply = QPushButton(" Apply Selected Updates to WooCommerce")
        self.btn_apply.setIcon(get_icon("check", color="#FFFFFF", size=14))
        self.btn_apply.setProperty("class", "successBtn")
        self.btn_apply.setEnabled(False)
        self.btn_apply.clicked.connect(self.start_apply_updates)
        act_row.addWidget(self.btn_apply)

        layout.addLayout(act_row)

        # 5. Enhanced 13-Column Product Update Review Table
        self.table = QTableWidget()
        self.table.setColumnCount(13)
        self.table.setHorizontalHeaderLabels([
            "Select",
            "Product Title",
            "Woo ID",
            "SKU",
            "Supplier",
            "Current Woo Price",
            "Current Sup Price",
            "Proposed Woo Price",
            "Current Woo Stock",
            "Supplier Stock",
            "Required Woo Stock",
            "Status",
            "Update Reason"
        ])

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 50)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Fixed)
        self.table.setColumnWidth(2, 70)
        header.setSectionResizeMode(3, QHeaderView.Fixed)
        self.table.setColumnWidth(3, 90)
        header.setSectionResizeMode(4, QHeaderView.Fixed)
        self.table.setColumnWidth(4, 85)
        header.setSectionResizeMode(5, QHeaderView.Fixed)
        self.table.setColumnWidth(5, 110)
        header.setSectionResizeMode(6, QHeaderView.Fixed)
        self.table.setColumnWidth(6, 110)
        header.setSectionResizeMode(7, QHeaderView.Fixed)
        self.table.setColumnWidth(7, 115)
        header.setSectionResizeMode(8, QHeaderView.Fixed)
        self.table.setColumnWidth(8, 110)
        header.setSectionResizeMode(9, QHeaderView.Fixed)
        self.table.setColumnWidth(9, 95)
        header.setSectionResizeMode(10, QHeaderView.Fixed)
        self.table.setColumnWidth(10, 115)
        header.setSectionResizeMode(11, QHeaderView.Fixed)
        self.table.setColumnWidth(11, 115)
        header.setSectionResizeMode(12, QHeaderView.Interactive)
        self.table.setColumnWidth(12, 220)

        self.table.setAlternatingRowColors(True)
        self.table.itemChanged.connect(self.on_table_item_changed)
        layout.addWidget(self.table, 1)

        # Connect filter controls
        self.cat_url_edit.returnPressed.connect(self.load_tracked)
        self.sup_combo.currentIndexChanged.connect(self.load_tracked)

        # Initial load
        self.load_tracked()

    def load_tracked(self):
        sup_text = self.sup_combo.currentText()
        sup_name = None if sup_text == "All Suppliers" else sup_text
        cat_url = self.cat_url_edit.text().strip() or None

        tracked = update_engine.load_tracked_candidates(supplier_name=sup_name, category_url=cat_url)

        if cat_url and not tracked:
            self.lbl_tracked_count.setText(f"Tracked products: 0 (No match for category filter)")
            self.lbl_tracked_count.setStyleSheet("color: #DC2626; font-weight: 600;")
            self.status_lbl.setText(f"No tracked products found matching category filter: '{cat_url}'")
            self.verified_items = []
            self.populate_table()
            self.btn_verify.setEnabled(False)
            self.btn_apply.setEnabled(False)
            return

        filter_info = f" (Category: {cat_url})" if cat_url else ""
        self.lbl_tracked_count.setText(f"Tracked products ready for verification: {len(tracked)}{filter_info}")
        self.lbl_tracked_count.setStyleSheet("color: #64748B; font-weight: 600;")
        self.status_lbl.setText("")
        self.verified_items = []
        for tp in tracked:
            self.verified_items.append({
                "tracked_product": tp,
                "title": tp.title,
                "woo_product_id": tp.woo_product_id,
                "woo_sku": tp.woo_sku or "",
                "supplier_name": tp.supplier_name,
                "current_woo_price": tp.last_pixatech_price or 0.0,
                "previous_pixatech_price": tp.last_pixatech_price or 0.0,
                "current_supplier_price": None,
                "previous_supplier_price": tp.last_supplier_price,
                "proposed_pixatech_price": None,
                "current_woo_stock": tp.last_availability or "unknown",
                "supplier_stock": "unknown",
                "required_woo_stock": None,
                "previous_availability": tp.last_availability,
                "price_diff": 0.0,
                "price_change_required": False,
                "stock_change_required": False,
                "stock_changed": False,
                "verification_status": "unverified",
                "review_status": "pending_verification",
                "update_reason": "Not verified yet (click Verify)",
                "selected": False,
                "update_applied": False
            })
        self.populate_table()
        self.btn_verify.setEnabled(len(tracked) > 0)
        self.btn_apply.setEnabled(False)

    def start_verification(self):
        # Synchronize candidate list with current filter options before launching
        sup_text = self.sup_combo.currentText()
        sup_name = None if sup_text == "All Suppliers" else sup_text
        cat_url = self.cat_url_edit.text().strip() or None

        tracked = update_engine.load_tracked_candidates(supplier_name=sup_name, category_url=cat_url)

        if cat_url and not tracked:
            # If user provided a category URL that did not match or has 0 products:
            # Show clear error and NEVER silently fall back to all products!
            QMessageBox.warning(
                self,
                "Category Filter Not Found",
                f"No tracked products were found matching the category filter:\n\n"
                f"'{cat_url}'\n\n"
                "Please verify the category URL or leave the field blank to verify all tracked products."
            )
            self.status_lbl.setText(f"Verification aborted: Category filter '{cat_url}' matched 0 products.")
            return

        if not tracked:
            QMessageBox.information(self, "No Products", "No tracked products available to verify.")
            return

        # Prepare verified_items exclusively for the filtered candidates
        self.verified_items = []
        for tp in tracked:
            self.verified_items.append({
                "tracked_product": tp,
                "title": tp.title,
                "woo_product_id": tp.woo_product_id,
                "woo_sku": tp.woo_sku or "",
                "supplier_name": tp.supplier_name,
                "current_woo_price": tp.last_pixatech_price or 0.0,
                "previous_pixatech_price": tp.last_pixatech_price or 0.0,
                "current_supplier_price": None,
                "previous_supplier_price": tp.last_supplier_price,
                "proposed_pixatech_price": None,
                "current_woo_stock": tp.last_availability or "unknown",
                "supplier_stock": "unknown",
                "required_woo_stock": None,
                "previous_availability": tp.last_availability,
                "price_diff": 0.0,
                "price_change_required": False,
                "stock_change_required": False,
                "stock_changed": False,
                "verification_status": "unverified",
                "review_status": "pending_verification",
                "update_reason": "Verifying live prices and stock...",
                "selected": False,
                "update_applied": False
            })

        self.populate_table()

        self.btn_verify.setEnabled(False)
        self.btn_load.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, len(tracked))
        self.progress_bar.setValue(0)
        self.status_lbl.setText(f"Starting verification of {len(tracked)} tracked product(s)...")

        self.worker = WorkerThread(
            update_engine.verify_tracked_products,
            tracked_products=tracked
        )
        self.worker.progress.connect(self.on_verify_progress)
        self.worker.finished.connect(self.on_verify_finished)
        self.worker.error.connect(self.on_verify_error)
        self.worker.start()

    def on_verify_progress(self, cur, tot, msg):
        self.progress_bar.setValue(cur)
        self.status_lbl.setText(msg)

    def on_verify_finished(self, result):
        verified_items, op_id = result
        self.verified_items = verified_items
        self.btn_verify.setEnabled(True)
        self.btn_load.setEnabled(True)

        # Set progress bar to 100% only now when worker has completely finished
        self.progress_bar.setValue(self.progress_bar.maximum())

        changes_count = len([i for i in verified_items if i.get("review_status") == "change_detected"])
        price_changes = len([i for i in verified_items if i.get("price_change_required")])
        stock_changes = len([i for i in verified_items if i.get("stock_change_required")])
        errors_count = len([i for i in verified_items if i.get("verification_status") != "verified"])

        self.status_lbl.setText(
            f"Verification complete: {len(verified_items)} checked | "
            f"{changes_count} changes required ({price_changes} price, {stock_changes} stock) | "
            f"{errors_count} errors/unavailable."
        )
        self.populate_table()
        self.update_apply_button_state()
        self.progress_bar.setVisible(False)

    def on_verify_error(self, err):
        self.btn_verify.setEnabled(True)
        self.btn_load.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_lbl.setText(f"Verification error: {err}")
        QMessageBox.critical(self, "Error", f"Verification encountered an error:\n{err}")

    def populate_table(self):
        self._updating_table = True
        self.table.setUpdatesEnabled(False)
        self.table.blockSignals(True)
        try:
            self.table.setRowCount(len(self.verified_items))

            # Fonts & Brushes
            bold_font = QFont()
            bold_font.setBold(True)

            red_brush = QBrush(QColor("#DC2626"))         # High-contrast Red for required actions
            dark_red_brush = QBrush(QColor("#F87171"))
            green_brush = QBrush(QColor("#22C55E"))       # Vibrant Green for in-stock or updated
            gray_brush = QBrush(QColor("#94A3B8"))        # Neutral muted gray
            amber_brush = QBrush(QColor("#F59E0B"))       # Amber for error/warning

            red_bg_brush = QBrush(QColor(48, 18, 24))     # Deep dark-red row tint
            amber_bg_brush = QBrush(QColor(46, 32, 12))   # Deep dark-amber row tint

            for row, item in enumerate(self.verified_items):
                rev_status = item.get("review_status", "pending")
                verif_status = item.get("verification_status", "unverified")
                update_applied = item.get("update_applied", False)

                is_action_required = (rev_status == "change_detected" and not update_applied)
                is_error = (verif_status != "verified" and not update_applied)

                # Determine background tint for the row
                if is_action_required:
                    row_bg = red_bg_brush
                elif is_error:
                    row_bg = amber_bg_brush
                else:
                    row_bg = None

                # 0. Selection Checkbox
                chk = QTableWidgetItem()
                chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
                chk.setCheckState(Qt.Checked if item.get("selected") else Qt.Unchecked)
                if row_bg:
                    chk.setBackground(row_bg)
                self.table.setItem(row, 0, chk)

                # 1. Product Title (Highlighted in bold RED if action required)
                title_item = QTableWidgetItem(item["title"])
                if is_action_required:
                    title_item.setFont(bold_font)
                    title_item.setForeground(red_brush)
                elif update_applied:
                    title_item.setForeground(green_brush)
                if row_bg:
                    title_item.setBackground(row_bg)
                self.table.setItem(row, 1, title_item)

                # 2. Woo Product ID
                woo_id_str = str(item.get("woo_product_id") or "-")
                woo_id_item = QTableWidgetItem(woo_id_str)
                woo_id_item.setTextAlignment(Qt.AlignCenter)
                if row_bg:
                    woo_id_item.setBackground(row_bg)
                self.table.setItem(row, 2, woo_id_item)

                # 3. SKU
                sku_item = QTableWidgetItem(str(item.get("woo_sku") or "-"))
                sku_item.setTextAlignment(Qt.AlignCenter)
                if row_bg:
                    sku_item.setBackground(row_bg)
                self.table.setItem(row, 3, sku_item)

                # 4. Supplier
                sup_item = QTableWidgetItem(str(item.get("supplier_name") or "-"))
                sup_item.setTextAlignment(Qt.AlignCenter)
                if row_bg:
                    sup_item.setBackground(row_bg)
                self.table.setItem(row, 4, sup_item)

                # 5. Current Woo Price
                curr_woo_p = item.get("current_woo_price")
                curr_woo_p_str = f"{curr_woo_p:.2f} MAD" if (curr_woo_p and curr_woo_p > 0) else "-"
                cwp_item = QTableWidgetItem(curr_woo_p_str)
                cwp_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if row_bg:
                    cwp_item.setBackground(row_bg)
                self.table.setItem(row, 5, cwp_item)

                # 6. Current Supplier Price
                curr_sup_p = item.get("current_supplier_price")
                curr_sup_p_str = f"{curr_sup_p:.2f} MAD" if (curr_sup_p and curr_sup_p > 0) else "-"
                csp_item = QTableWidgetItem(curr_sup_p_str)
                csp_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if row_bg:
                    csp_item.setBackground(row_bg)
                self.table.setItem(row, 6, csp_item)

                # 7. Proposed Woo Price
                prop_p = item.get("proposed_pixatech_price")
                prop_p_str = f"{prop_p:.2f} MAD" if (prop_p and prop_p > 0) else "-"
                pp_item = QTableWidgetItem(prop_p_str)
                pp_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if item.get("price_change_required") and not update_applied:
                    pp_item.setFont(bold_font)
                    pp_item.setForeground(dark_red_brush)
                if row_bg:
                    pp_item.setBackground(row_bg)
                self.table.setItem(row, 7, pp_item)

                # 8. Current Woo Stock
                curr_woo_st = format_stock_display(item.get("current_woo_stock"))
                cws_item = QTableWidgetItem(curr_woo_st)
                cws_item.setTextAlignment(Qt.AlignCenter)
                if "out" in curr_woo_st.lower():
                    cws_item.setForeground(red_brush)
                elif "in" in curr_woo_st.lower():
                    cws_item.setForeground(green_brush)
                elif "backorder" in curr_woo_st.lower():
                    cws_item.setForeground(amber_brush)
                if row_bg:
                    cws_item.setBackground(row_bg)
                self.table.setItem(row, 8, cws_item)

                # 9. Supplier Stock
                sup_st = format_stock_display(item.get("supplier_stock"))
                ss_item = QTableWidgetItem(sup_st)
                ss_item.setTextAlignment(Qt.AlignCenter)
                if "out" in sup_st.lower():
                    ss_item.setForeground(red_brush)
                elif "in" in sup_st.lower():
                    ss_item.setForeground(green_brush)
                if row_bg:
                    ss_item.setBackground(row_bg)
                self.table.setItem(row, 9, ss_item)

                # 10. Required Woo Stock After Update
                req_woo_st = format_stock_display(item.get("required_woo_stock"))
                rws_item = QTableWidgetItem(req_woo_st)
                rws_item.setTextAlignment(Qt.AlignCenter)
                if item.get("stock_change_required") and not update_applied:
                    rws_item.setFont(bold_font)
                    rws_item.setForeground(red_brush)
                elif "out" in req_woo_st.lower():
                    rws_item.setForeground(red_brush)
                elif "in" in req_woo_st.lower():
                    rws_item.setForeground(green_brush)
                if row_bg:
                    rws_item.setBackground(row_bg)
                self.table.setItem(row, 10, rws_item)

                # 11. Status Badge
                if update_applied:
                    status_str = "Updated"
                    status_color = green_brush
                elif is_action_required:
                    status_str = "Change Required"
                    status_color = red_brush
                elif is_error:
                    status_str = "Error"
                    status_color = amber_brush
                elif rev_status == "unchanged":
                    status_str = "Unchanged"
                    status_color = gray_brush
                else:
                    status_str = rev_status.replace("_", " ").title()
                    status_color = gray_brush

                status_item = QTableWidgetItem(status_str)
                status_item.setTextAlignment(Qt.AlignCenter)
                status_item.setFont(bold_font if is_action_required or update_applied else self.font())
                status_item.setForeground(status_color)
                if row_bg:
                    status_item.setBackground(row_bg)
                self.table.setItem(row, 11, status_item)

                # 12. Update Reason (Explains why product is highlighted in red)
                reason_str = item.get("update_reason") or "-"
                reason_item = QTableWidgetItem(reason_str)
                if is_action_required:
                    reason_item.setFont(bold_font)
                    reason_item.setForeground(red_brush)
                elif update_applied:
                    reason_item.setForeground(green_brush)
                elif is_error:
                    reason_item.setForeground(amber_brush)
                else:
                    reason_item.setForeground(gray_brush)
                if row_bg:
                    reason_item.setBackground(row_bg)
                self.table.setItem(row, 12, reason_item)
        finally:
            self._updating_table = False
            self.table.blockSignals(False)
            self.table.setUpdatesEnabled(True)
            self.table.viewport().update()

        self.update_apply_button_state()

    def on_table_item_changed(self, item: QTableWidgetItem):
        if self._updating_table:
            return
        if item.column() == 0:
            row = item.row()
            if 0 <= row < len(self.verified_items):
                self.verified_items[row]["selected"] = (item.checkState() == Qt.Checked)
            self.update_apply_button_state()

    def update_apply_button_state(self):
        selected_count = len([i for i in self.verified_items if i.get("selected")])
        self.btn_apply.setEnabled(selected_count > 0)
        if selected_count > 0:
            self.btn_apply.setText(f"✓ Apply ({selected_count}) Selected Updates to WooCommerce")
        else:
            self.btn_apply.setText("✓ Apply Selected Updates to WooCommerce")

    def set_all_selection(self, select: bool):
        self._updating_table = True
        for row in range(self.table.rowCount()):
            chk = self.table.item(row, 0)
            if chk:
                chk.setCheckState(Qt.Checked if select else Qt.Unchecked)
            if row < len(self.verified_items):
                self.verified_items[row]["selected"] = select
        self._updating_table = False
        self.update_apply_button_state()

    def select_changes_only(self):
        self._updating_table = True
        for row, item in enumerate(self.verified_items):
            is_change = (item.get("review_status") == "change_detected" and not item.get("update_applied"))
            chk = self.table.item(row, 0)
            if chk:
                chk.setCheckState(Qt.Checked if is_change else Qt.Unchecked)
            item["selected"] = is_change
        self._updating_table = False
        self.update_apply_button_state()

    def start_apply_updates(self):
        selected_items = [item for item in self.verified_items if item.get("selected")]

        if not selected_items:
            QMessageBox.warning(self, "No Selection", "Please select at least one item to update.")
            return

        price_updates = len([i for i in selected_items if i.get("price_change_required")])
        stock_updates = len([i for i in selected_items if i.get("stock_change_required")])

        confirm = QMessageBox.question(
            self,
            "Confirm Live Product Updates",
            f"Are you sure you want to apply updates for {len(selected_items)} product(s) in WooCommerce?\n\n"
            f"• Price updates to apply: {price_updates}\n"
            f"• Stock status updates to apply: {stock_updates}\n\n"
            "This will safely modify your live store's regular prices and/or stock status for the selected products.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if confirm != QMessageBox.Yes:
            return

        self.btn_apply.setEnabled(False)
        self.btn_verify.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, len(selected_items))
        self.progress_bar.setValue(0)
        self.status_lbl.setText("Applying approved price and stock updates in WooCommerce...")

        self.worker = WorkerThread(
            update_engine.apply_approved_updates,
            approved_items=selected_items,
            user_approved=True
        )
        self.worker.progress.connect(self.on_apply_progress)
        self.worker.finished.connect(self.on_apply_finished)
        self.worker.error.connect(self.on_apply_error)
        self.worker.start()

    def on_apply_progress(self, cur, tot, msg):
        self.progress_bar.setValue(cur)
        self.status_lbl.setText(msg)

    def on_apply_finished(self, result):
        updated, failed, errors, op_id = result
        self.btn_verify.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_lbl.setText(f"Update operation complete: {updated} updated, {failed} failed.")

        # Re-populate the table with current updated state
        self.populate_table()

        msg = f"Update Operation Complete!\n\nSuccessfully Updated: {updated}\nFailed: {failed}"
        if errors:
            msg += "\n\nError details:\n" + "\n".join(errors[:5])
        QMessageBox.information(self, "Update Finished", msg)

    def on_apply_error(self, err):
        self.btn_apply.setEnabled(True)
        self.btn_verify.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_lbl.setText(f"Update error: {err}")
        QMessageBox.critical(self, "Error", f"Failed applying updates:\n{err}")
