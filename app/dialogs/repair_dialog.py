"""
Repair Dialog for existing imported WooCommerce products.
Safely corrects missing Fiche Technique (short description), category assignment,
and Yoast SEO metadata without modifying price, images, or full description.
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QTextEdit, QProgressBar, QMessageBox, QFrame
)
from PySide6.QtCore import Qt

from core.import_engine import import_engine
from core.woo_client import woo_client
from core.description_cleaner import strip_unwanted_css
from app.widgets.async_worker import WorkerThread
from app.styles.icons import get_icon
from app.styles.theme import (
    COLOR_TEXT_PRIMARY, COLOR_TEXT_MUTED, COLOR_PRIMARY,
    COLOR_CYAN, COLOR_SUCCESS
)


class RepairProductDialog(QDialog):
    """Dialog for safely repairing an existing WooCommerce product."""

    def __init__(self, default_woo_id: int = 11644, parent=None):
        super().__init__(parent)
        self.default_woo_id = default_woo_id
        self.preview_data = {}
        self.worker = None
        self._short_changed = False
        self.setWindowTitle(f"Repair Existing WooCommerce Product #{default_woo_id}")
        self.resize(800, 640)
        self.init_ui()
        self.load_preview()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        # Header Info Card
        header = QLabel("Repair Existing WooCommerce Product")
        header.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {COLOR_TEXT_PRIMARY};")
        layout.addWidget(header)

        sub_info = QLabel(
            "This utility updates ONLY the Short Description (Fiche Technique), Category Assignment, "
            "and Yoast SEO metadata for the existing product in WooCommerce. "
            "It will NEVER create a duplicate product, and will NOT alter existing prices, images, or full descriptions."
        )
        sub_info.setWordWrap(True)
        sub_info.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 12px;")
        layout.addWidget(sub_info)

        # ID & Category row
        id_row = QHBoxLayout()
        id_row.addWidget(QLabel("WooCommerce Product ID:"))
        self.woo_id_edit = QLineEdit(str(self.default_woo_id))
        id_row.addWidget(self.woo_id_edit, 1)

        id_row.addWidget(QLabel("Destination Category URL:"))
        self.cat_url_edit = QLineEdit("https://yourstore.example/product-category/image-son/peripheriques/souris/")
        id_row.addWidget(self.cat_url_edit, 3)

        self.btn_fetch_preview = QPushButton(" Fetch Correction Preview")
        self.btn_fetch_preview.setIcon(get_icon("activity", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_fetch_preview.setProperty("class", "secondaryBtn")
        self.btn_fetch_preview.clicked.connect(self.load_preview)
        id_row.addWidget(self.btn_fetch_preview)
        layout.addLayout(id_row)

        # Progress bar & Status
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setRange(0, 0)
        layout.addWidget(self.progress_bar)

        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet("font-size: 12px; color: #2563EB;")
        layout.addWidget(self.status_lbl)

        # Content Card with Fields to Update
        content_frame = QFrame()
        content_frame.setProperty("class", "contentCard")
        cf_layout = QVBoxLayout(content_frame)
        cf_layout.setSpacing(10)

        # 1. Category Assignment
        self.lbl_cat_info = QLabel("Target Category: Resolving...")
        self.lbl_cat_info.setStyleSheet("font-weight: 700; color: #0284C7;")
        cf_layout.addWidget(self.lbl_cat_info)

        # 2. Short Description / Fiche Technique Preview
        cf_layout.addWidget(QLabel("Fiche Technique to be saved into Short Description:"))
        self.short_desc_preview = QTextEdit()
        self.short_desc_preview.setMaximumHeight(160)
        cf_layout.addWidget(self.short_desc_preview)

        # 3. Yoast Focus Keyphrase
        cf_layout.addWidget(QLabel("Yoast Focus Keyphrase:"))
        self.focus_kw_edit = QLineEdit()
        cf_layout.addWidget(self.focus_kw_edit)

        # 4. Yoast Meta Description
        cf_layout.addWidget(QLabel("Yoast Meta Description:"))
        self.meta_desc_edit = QTextEdit()
        self.meta_desc_edit.setMaximumHeight(70)
        cf_layout.addWidget(self.meta_desc_edit)

        layout.addWidget(content_frame, 1)

        # Footer Action Buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        self.btn_cancel = QPushButton(" Cancel")
        self.btn_cancel.setIcon(get_icon("x", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_cancel.setProperty("class", "secondaryBtn")
        self.btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_cancel)

        self.btn_apply = QPushButton(" Apply Approved Correction")
        self.btn_apply.setIcon(get_icon("check", color="#FFFFFF", size=14))
        self.btn_apply.setProperty("class", "successBtn")
        self.btn_apply.setEnabled(False)
        self.btn_apply.clicked.connect(self.apply_correction)
        btn_row.addWidget(self.btn_apply)

        layout.addLayout(btn_row)

    def load_preview(self):
        try:
            woo_id = int(self.woo_id_edit.text().strip())
        except ValueError:
            QMessageBox.warning(self, "Invalid ID", "Please enter a valid numeric WooCommerce product ID.")
            return

        cat_url = self.cat_url_edit.text().strip()

        self.btn_fetch_preview.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.status_lbl.setText("Extracting Fiche Technique and resolving WooCommerce metadata...")

        def run_preview():
            return import_engine.repair_imported_product(
                woo_product_id=woo_id,
                destination_category_url=cat_url,
                user_approved=False
            )

        self.worker = WorkerThread(run_preview)
        self.worker.finished.connect(self.on_preview_finished)
        self.worker.error.connect(self.on_preview_error)
        self.worker.start()

    def on_preview_finished(self, result):
        self.btn_fetch_preview.setEnabled(True)
        self.progress_bar.setVisible(False)
        success, msg, data = result

        if not data:
            self.status_lbl.setText(f"✕ {msg}")
            QMessageBox.warning(self, "Preview Failed", msg)
            return

        self.preview_data = data
        self.status_lbl.setText("✓ Preview loaded. Review details and approve update.")

        # Update fields
        cat_id = data.get("category_id")
        cat_name = data.get("category_name", "Souris")
        hierarchy = data.get("category_hierarchy", "")
        self.lbl_cat_info.setText(f"✓ Target Category: {cat_name} (ID #{cat_id}) | Hierarchy: {hierarchy}")

        self.short_desc_preview.setHtml(data.get("short_description", ""))
        self.short_desc_preview.document().setModified(False)
        self._short_changed = False
        try:
            self.short_desc_preview.textChanged.disconnect(self._on_short_changed)
        except Exception:
            pass
        self.short_desc_preview.textChanged.connect(self._on_short_changed)
        self.focus_kw_edit.setText(data.get("focus_keyphrase", ""))
        self.meta_desc_edit.setText(data.get("meta_description", ""))

        self.btn_apply.setEnabled(True)

    def _on_short_changed(self):
        self._short_changed = True

    def on_preview_error(self, err):
        self.btn_fetch_preview.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_lbl.setText(f"✕ Error: {err}")
        QMessageBox.critical(self, "Error", f"Failed generating preview:\n{err}")

    def apply_correction(self):
        try:
            woo_id = int(self.woo_id_edit.text().strip())
        except ValueError:
            return

        confirm = QMessageBox.question(
            self,
            "Confirm Safe Correction",
            f"Are you sure you want to update product #{woo_id} in WooCommerce?\n\n"
            f"- Short description: Fiche Technique\n"
            f"- Category: ID #{self.preview_data.get('category_id')} ({self.preview_data.get('category_name')})\n"
            f"- Yoast Focus Keyphrase: {self.focus_kw_edit.text()}\n"
            f"- Yoast Meta Description: {self.meta_desc_edit.toPlainText()[:60]}...\n\n"
            "This will update ONLY these fields on the existing product.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if confirm != QMessageBox.Yes:
            return

        self.btn_apply.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.status_lbl.setText(f"Applying approved correction to product #{woo_id}...")

        cat_url = self.cat_url_edit.text().strip()

        # Update candidate preview data with any user edits
        def run_update():
            # Build payload directly with user-approved edits
            cat_id = self.preview_data.get("category_id")

            if self._short_changed or self.short_desc_preview.document().isModified():
                short_desc = strip_unwanted_css(self.short_desc_preview.toHtml())
            else:
                short_desc = strip_unwanted_css(self.preview_data.get("short_description") or "")

            fields = {
                "short_description": short_desc,
                "categories": [{"id": cat_id}],
                "meta_data": [
                    {"key": "_yoast_wpseo_focuskw", "value": self.focus_kw_edit.text().strip()},
                    {"key": "_yoast_wpseo_metadesc", "value": self.meta_desc_edit.toPlainText().strip()},
                    {"key": "_yoast_wpseo_primary_product_cat", "value": str(cat_id)}
                ]
            }
            return woo_client.update_product_fields(
                product_id=woo_id,
                fields_payload=fields,
                user_approved=True,
                note="Safe correction for short_description, category, and Yoast SEO"
            )

        self.worker = WorkerThread(run_update)
        self.worker.finished.connect(self.on_update_finished)
        self.worker.error.connect(self.on_update_error)
        self.worker.start()

    def on_update_finished(self, result):
        self.btn_apply.setEnabled(True)
        self.progress_bar.setVisible(False)
        success, msg, verif = result

        if success:
            cat_ok = verif.get("category_verified")
            seo_ok = verif.get("seo_verified")
            short_ok = verif.get("short_description_verified")

            result_msg = (
                f"Product successfully updated!\n\n"
                f"- Category Verified: {'YES' if cat_ok else 'NO'}\n"
                f"- Short Description (Fiche Technique) Verified: {'YES' if short_ok else 'NO'}\n"
                f"- Yoast SEO Metadata Verified: {'YES' if seo_ok else 'NO'}\n\n"
                f"Details: {msg}"
            )
            QMessageBox.information(self, "Correction Complete", result_msg)
            self.accept()
        else:
            QMessageBox.critical(self, "Update Failed", f"Could not update product:\n{msg}")

    def on_update_error(self, err):
        self.btn_apply.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_lbl.setText(f"✕ Update error: {err}")
        QMessageBox.critical(self, "Error", f"Update error:\n{err}")
