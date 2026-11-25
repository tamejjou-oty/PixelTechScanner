"""
Import Products Page for PixelTech Scanner.
Dedicated, independent workspace for discovering new supplier products, comparing with Pixatech,
reviewing details and cleaned descriptions, and importing approved products into WooCommerce.
"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QProgressBar, QMessageBox, QFrame, QCheckBox
)
from PySide6.QtCore import Qt

from core.import_engine import import_engine
from core.pricing_engine import pricing_engine
from core.woo_client import woo_client
from database.models import ScrapedCandidate
from app.dialogs.product_preview_dialog import ProductPreviewDialog
from app.dialogs.repair_dialog import RepairProductDialog
from app.widgets.async_worker import WorkerThread
from core.logging_manager import logger
from app.styles.icons import get_icon
from app.styles.theme import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_DANGER,
    COLOR_TEXT_PRIMARY, COLOR_TEXT_MUTED
)


class ImportPage(QWidget):
    """Dedicated Import Products workspace."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.candidates = []
        self.worker = None
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        # Header
        title_box = QVBoxLayout()
        title = QLabel("Import Products")
        title.setProperty("class", "pageHeaderTitle")
        subtitle = QLabel("Discover new supplier products, compare with Pixatech store, and import approved items.")
        subtitle.setProperty("class", "pageHeaderSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        layout.addLayout(title_box)

        # Configuration Card
        cfg_frame = QFrame()
        cfg_frame.setProperty("class", "contentCard")
        cf_layout = QVBoxLayout(cfg_frame)
        cf_layout.setSpacing(10)

        row1 = QHBoxLayout()
        # Supplier Selector
        sup_box = QVBoxLayout()
        sup_box.addWidget(QLabel("Supplier:"))
        self.sup_combo = QComboBox()
        self.sup_combo.addItems(["SupplierA", "SupplierB"])
        self.sup_combo.currentIndexChanged.connect(self.update_rule_hint)
        sup_box.addWidget(self.sup_combo)
        row1.addLayout(sup_box, 1)

        # Supplier Category URL
        sup_url_box = QVBoxLayout()
        sup_url_box.addWidget(QLabel("Supplier Category URL:"))
        self.sup_url_edit = QLineEdit("https://suppliera.example/product-category/peripheriques/souris/")
        self.sup_url_edit.textChanged.connect(self.update_rule_hint)
        sup_url_box.addWidget(self.sup_url_edit)
        row1.addLayout(sup_url_box, 3)

        # Pixatech Category URL
        pixa_url_box = QVBoxLayout()
        pixa_url_box.addWidget(QLabel("Pixatech Destination Category URL:"))
        self.pixa_url_edit = QLineEdit("https://pixatech.ma/product-category/image-son/peripheriques/souris/")
        self.pixa_url_edit.textChanged.connect(self.update_rule_hint)
        pixa_url_box.addWidget(self.pixa_url_edit)
        row1.addLayout(pixa_url_box, 3)

        cf_layout.addLayout(row1)

        # Row 2: Pricing rule & Category banner
        row2 = QVBoxLayout()
        banner_row = QHBoxLayout()
        self.rule_hint_lbl = QLabel()
        self.rule_hint_lbl.setStyleSheet("color: #059669; font-weight: 600;")
        banner_row.addWidget(self.rule_hint_lbl)

        banner_row.addStretch()

        self.chk_stop_rupture = QCheckBox("Early Stop at first 'Rupture de stock'")
        self.chk_stop_rupture.setChecked(True)
        banner_row.addWidget(self.chk_stop_rupture)

        self.btn_scan = QPushButton(" Scan Supplier Category")
        self.btn_scan.setIcon(get_icon("search", color="#FFFFFF", size=14))
        self.btn_scan.setProperty("class", "primaryBtn")
        self.btn_scan.clicked.connect(self.start_scan)
        banner_row.addWidget(self.btn_scan)

        row2.addLayout(banner_row)

        self.cat_hint_lbl = QLabel()
        self.cat_hint_lbl.setStyleSheet("color: #0284C7; font-size: 11px; font-weight: 600;")
        row2.addWidget(self.cat_hint_lbl)

        self.update_rule_hint()

        cf_layout.addLayout(row2)
        layout.addWidget(cfg_frame)

        # Progress Section
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet("color: #64748B; font-size: 12px;")
        layout.addWidget(self.status_lbl)

        # Action Buttons Row
        act_row = QHBoxLayout()
        self.btn_select_all = QPushButton("Select All")
        self.btn_select_all.setProperty("class", "secondaryBtn")
        self.btn_select_all.clicked.connect(lambda: self.set_all_selection(True))
        act_row.addWidget(self.btn_select_all)

        self.btn_select_instock = QPushButton("Select Verified In-Stock")
        self.btn_select_instock.setProperty("class", "secondaryBtn")
        self.btn_select_instock.clicked.connect(self.select_in_stock_only)
        act_row.addWidget(self.btn_select_instock)

        self.btn_clear_sel = QPushButton("Deselect All")
        self.btn_clear_sel.setProperty("class", "secondaryBtn")
        self.btn_clear_sel.clicked.connect(lambda: self.set_all_selection(False))
        act_row.addWidget(self.btn_clear_sel)

        self.btn_preview = QPushButton(" Preview Selected Details")
        self.btn_preview.setIcon(get_icon("eye", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_preview.setProperty("class", "secondaryBtn")
        self.btn_preview.clicked.connect(self.preview_selected_product)
        act_row.addWidget(self.btn_preview)

        self.btn_repair = QPushButton(" Repair Existing Product (#11644)")
        self.btn_repair.setIcon(get_icon("sliders", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_repair.setProperty("class", "secondaryBtn")
        self.btn_repair.clicked.connect(self.open_repair_dialog)
        act_row.addWidget(self.btn_repair)

        act_row.addStretch()

        self.btn_import = QPushButton(" Import Approved Products into WooCommerce")
        self.btn_import.setIcon(get_icon("download", color="#FFFFFF", size=14))
        self.btn_import.setProperty("class", "successBtn")
        self.btn_import.setEnabled(False)
        self.btn_import.clicked.connect(self.start_import)
        act_row.addWidget(self.btn_import)

        layout.addLayout(act_row)

        # Candidate Table
        self.table = QTableWidget()
        self.table.setColumnCount(9)
        self.table.setHorizontalHeaderLabels([
            "Select", "Product Title", "Supplier Price", "Availability",
            "Proposed Price", "Fiche Technique", "Category ID", "Review Status", "SKU / Ref"
        ])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.itemDoubleClicked.connect(self.on_table_double_click)
        layout.addWidget(self.table, 1)

    def update_rule_hint(self):
        sup_name = self.sup_combo.currentText()
        sup_url = self.sup_url_edit.text().strip()
        pixa_url = self.pixa_url_edit.text().strip()

        # Check pricing rule
        _, desc, rule = pricing_engine.calculate_price(
            supplier_price=100.0,
            supplier_name=sup_name,
            supplier_category_url=sup_url,
            pixatech_category_url=pixa_url
        )
        if rule:
            self.rule_hint_lbl.setText(f"✓ Pricing Rule: {rule.pricing_mode.title()} Margin ({rule.margin_value} {'MAD' if rule.pricing_mode == 'fixed' else '%'})")
            self.rule_hint_lbl.setStyleSheet("color: #059669; font-weight: 600;")
        else:
            self.rule_hint_lbl.setText("⚠ No category pricing rule configured for this category. Products will require review.")
            self.rule_hint_lbl.setStyleSheet("color: #D97706; font-weight: 600;")

        # Resolve category
        if pixa_url:
            cat_info = woo_client.resolve_category_by_url(pixa_url)
            if cat_info:
                self.cat_hint_lbl.setText(f"✓ WooCommerce Destination: {cat_info['name']} (ID #{cat_info['id']}) | Hierarchy: {cat_info['hierarchy']}")
                self.cat_hint_lbl.setStyleSheet("color: #0284C7; font-size: 11px; font-weight: 600;")
            else:
                self.cat_hint_lbl.setText("⚠ Destination Category URL not yet resolved in WooCommerce.")
                self.cat_hint_lbl.setStyleSheet("color: #D97706; font-size: 11px;")
        else:
            self.cat_hint_lbl.setText("")

    def open_repair_dialog(self):
        dlg = RepairProductDialog(default_woo_id=11644, parent=self)
        dlg.exec()

    def start_scan(self):
        sup_name = self.sup_combo.currentText()
        sup_url = self.sup_url_edit.text().strip()
        pixa_url = self.pixa_url_edit.text().strip()

        if not sup_url:
            QMessageBox.warning(self, "Missing URL", "Please enter a valid supplier category URL.")
            return

        self.btn_scan.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)
        self.status_lbl.setText("Scanning category pages...")

        self.worker = WorkerThread(
            import_engine.scan_and_compare,
            supplier_name=sup_name,
            supplier_category_url=sup_url,
            pixatech_category_url=pixa_url,
            stop_on_rupture=self.chk_stop_rupture.isChecked()
        )
        self.worker.progress.connect(self.on_scan_progress)
        self.worker.finished.connect(self.on_scan_finished)
        self.worker.error.connect(self.on_scan_error)
        self.worker.start()

    def on_scan_progress(self, current, total, msg):
        self.status_lbl.setText(msg)

    def on_scan_finished(self, result):
        candidates, metadata, op_id = result
        self.candidates = candidates
        self.btn_scan.setEnabled(True)
        self.progress_bar.setVisible(False)

        stop_reason = metadata.get("stop_reason", "")
        self.status_lbl.setText(f"Scan complete: {len(candidates)} products discovered. Stop reason: {stop_reason}")
        self.populate_table()
        self.btn_import.setEnabled(len(candidates) > 0)

    def on_scan_error(self, err_msg):
        self.btn_scan.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_lbl.setText(f"Scan failed: {err_msg}")
        QMessageBox.critical(self, "Scan Error", f"An error occurred while scanning:\n{err_msg}")

    def populate_table(self):
        self.table.setRowCount(len(self.candidates))
        for row, cand in enumerate(self.candidates):
            # Checkbox item
            chk_item = QTableWidgetItem()
            chk_item.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
            chk_item.setCheckState(Qt.Checked if cand.selected else Qt.Unchecked)
            self.table.setItem(row, 0, chk_item)

            self.table.setItem(row, 1, QTableWidgetItem(cand.title))

            price_str = f"{cand.supplier_price:.2f} MAD" if cand.supplier_price else "N/A"
            self.table.setItem(row, 2, QTableWidgetItem(price_str))

            # Stock
            avail_item = QTableWidgetItem(cand.availability.replace("_", " ").title())
            if cand.availability == "in_stock":
                avail_item.setForeground(Qt.darkGreen)
            elif cand.availability == "out_of_stock":
                avail_item.setForeground(Qt.red)
            self.table.setItem(row, 3, avail_item)

            prop_str = f"{cand.proposed_pixatech_price:.2f} MAD" if cand.proposed_pixatech_price else "Needs Review"
            self.table.setItem(row, 4, QTableWidgetItem(prop_str))

            # Fiche Technique status
            has_fiche = bool(cand.short_description or cand.cleaned_short_description)
            fiche_item = QTableWidgetItem("✓ Present" if has_fiche else "⚠ Missing")
            fiche_item.setForeground(Qt.darkGreen if has_fiche else Qt.darkYellow)
            self.table.setItem(row, 5, fiche_item)

            # Category ID
            cat_id_str = str(cand.destination_category_id or "Auto")
            self.table.setItem(row, 6, QTableWidgetItem(cat_id_str))

            rev_item = QTableWidgetItem(cand.review_status.replace("_", " ").title())
            if cand.review_status == "ready":
                rev_item.setForeground(Qt.darkGreen)
            else:
                rev_item.setForeground(Qt.darkYellow)
            self.table.setItem(row, 7, rev_item)

            ref_str = cand.supplier_reference or cand.supplier_sku or "-"
            self.table.setItem(row, 8, QTableWidgetItem(ref_str))

    def set_all_selection(self, select: bool):
        for row in range(self.table.rowCount()):
            chk = self.table.item(row, 0)
            if chk:
                chk.setCheckState(Qt.Checked if select else Qt.Unchecked)
            if row < len(self.candidates):
                self.candidates[row].selected = select

    def select_in_stock_only(self):
        for row, cand in enumerate(self.candidates):
            is_in_stock = (cand.availability == "in_stock" and cand.review_status == "ready")
            chk = self.table.item(row, 0)
            if chk:
                chk.setCheckState(Qt.Checked if is_in_stock else Qt.Unchecked)
            cand.selected = is_in_stock

    def on_table_double_click(self, item):
        row = item.row()
        if 0 <= row < len(self.candidates):
            self.open_preview_for_candidate(self.candidates[row])

    def preview_selected_product(self):
        current_row = self.table.currentRow()
        if 0 <= current_row < len(self.candidates):
            self.open_preview_for_candidate(self.candidates[current_row])
        else:
            QMessageBox.information(self, "Select Product", "Please click on a product row to preview its full details.")

    def open_preview_for_candidate(self, candidate: ScrapedCandidate):
        # Extract full details if not yet extracted
        if not candidate.specifications:
            self.status_lbl.setText(f"Extracting full details for {candidate.title[:30]}...")
            candidate = import_engine.extract_candidate_details(candidate)

        dialog = ProductPreviewDialog(candidate, self)
        if dialog.exec():
            # Approved
            self.populate_table()

    def start_import(self):
        # Sync selection from table
        selected_candidates = []
        for row, cand in enumerate(self.candidates):
            chk = self.table.item(row, 0)
            cand.selected = (chk and chk.checkState() == Qt.Checked)
            if cand.selected:
                selected_candidates.append(cand)

        if not selected_candidates:
            QMessageBox.warning(self, "No Products Selected", "Please select at least one product to import.")
            return

        # Ensure destination category ID is resolved for all selected candidates
        pixa_url = self.pixa_url_edit.text().strip()
        cat_info = woo_client.resolve_category_by_url(pixa_url)
        if cat_info:
            for cand in selected_candidates:
                if not cand.destination_category_id:
                    cand.destination_category_id = cat_info.get("id")
                    cand.destination_category_name = cat_info.get("name")
        else:
            QMessageBox.critical(
                self,
                "Category Resolution Failed",
                f"Cannot resolve WooCommerce category for destination URL:\n{pixa_url}\n\n"
                "Import halted to prevent creating uncategorized products."
            )
            return

        confirm = QMessageBox.question(
            self,
            "Confirm WooCommerce Import",
            f"Are you sure you want to import {len(selected_candidates)} approved product(s) into WooCommerce?\n\n"
            f"Destination Category: {self.pixa_url_edit.text()}\n"
            "This will create products in your live store and track them.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if confirm != QMessageBox.Yes:
            return

        self.btn_import.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, len(selected_candidates))
        self.progress_bar.setValue(0)

        self.worker = WorkerThread(
            import_engine.import_approved_candidates,
            candidates=selected_candidates,
            user_approved=True
        )
        self.worker.progress.connect(self.on_import_progress)
        self.worker.finished.connect(self.on_import_finished)
        self.worker.error.connect(self.on_import_error)
        self.worker.start()

    def on_import_progress(self, cur, tot, msg):
        self.progress_bar.setValue(cur)
        self.status_lbl.setText(msg)

    def on_import_finished(self, result):
        imported, failed, errors, op_id = result
        self.btn_import.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_lbl.setText(f"Import complete: {imported} imported successfully, {failed} failed.")

        msg = f"Import Operation Complete!\n\nSuccessfully Imported: {imported}\nFailed: {failed}"
        if errors:
            msg += "\n\nErrors encountered:\n" + "\n".join(errors[:5])
        QMessageBox.information(self, "Import Finished", msg)
        self.populate_table()

    def on_import_error(self, err_msg):
        self.btn_import.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_lbl.setText(f"Import failed: {err_msg}")
        QMessageBox.critical(self, "Import Error", f"An error occurred during import:\n{err_msg}")
