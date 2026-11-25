"""
Product Preview and Approval Dialog for PixelTech Scanner.
Presents full product details, separate Fiche Technique / Short Description,
destination category ID, pricing rule breakdown, and editable Yoast SEO metadata.
Requires explicit user approval before WooCommerce import.
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTabWidget, QTextEdit, QLineEdit, QTableWidget, QTableWidgetItem,
    QHeaderView, QFrame, QWidget
)
from PySide6.QtCore import Qt
from database.models import ScrapedCandidate
from core.seo_generator import seo_generator
from core.description_cleaner import strip_unwanted_css
from app.styles.icons import get_icon
from app.styles.theme import (
    COLOR_TEXT_PRIMARY, COLOR_TEXT_MUTED, COLOR_SUCCESS,
    COLOR_DANGER, COLOR_PRIMARY, COLOR_CYAN
)


class ProductPreviewDialog(QDialog):
    """Modal dialog displaying comprehensive product preview before import."""

    def __init__(self, candidate: ScrapedCandidate, parent=None):
        super().__init__(parent)
        self.candidate = candidate
        self.approved = False
        self._short_changed = False
        self._full_changed = False
        self.setWindowTitle(f"Product Preview: {candidate.title[:50]}")
        self.resize(900, 720)

        # Ensure SEO fields are generated if missing
        if not self.candidate.focus_keyphrase or not self.candidate.meta_description:
            seo_generator.enrich_candidate_seo(self.candidate)

        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 18, 20, 18)
        main_layout.setSpacing(14)

        # 1. Header Info Card
        header_frame = QFrame()
        header_frame.setProperty("class", "contentCard")
        hf_layout = QVBoxLayout(header_frame)
        hf_layout.setSpacing(8)

        title_lbl = QLabel(self.candidate.title)
        title_lbl.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {COLOR_TEXT_PRIMARY};")
        title_lbl.setWordWrap(True)
        hf_layout.addWidget(title_lbl)

        # Summary Bar (Price, Stock, SKU, Ref, Category)
        summary_row = QHBoxLayout()
        summary_row.setSpacing(16)

        def add_summary_item(lbl_text, val_text, color=None):
            box = QVBoxLayout()
            l = QLabel(lbl_text)
            l.setStyleSheet(f"font-size: 11px; color: {COLOR_TEXT_MUTED}; font-weight: 600;")
            v = QLabel(str(val_text))
            v_style = "font-size: 13px; font-weight: 700;"
            if color:
                v_style += f" color: {color};"
            v.setStyleSheet(v_style)
            box.addWidget(l)
            box.addWidget(v)
            summary_row.addLayout(box)

        add_summary_item("SUPPLIER", self.candidate.supplier_name)
        add_summary_item("SUPPLIER PRICE", f"{self.candidate.supplier_price:.2f} MAD" if self.candidate.supplier_price else "N/A")
        add_summary_item("PROPOSED PRICE", f"{self.candidate.proposed_pixatech_price:.2f} MAD" if self.candidate.proposed_pixatech_price else "Needs Rule", COLOR_PRIMARY)
        add_summary_item("AVAILABILITY", self.candidate.availability.replace("_", " ").title(), COLOR_SUCCESS if self.candidate.availability == "in_stock" else COLOR_DANGER)
        woo_stock_mapped = "instock" if self.candidate.availability == "in_stock" else "outofstock"
        add_summary_item("WOO STOCK", woo_stock_mapped, COLOR_SUCCESS if woo_stock_mapped == "instock" else COLOR_DANGER)
        add_summary_item("SKU / REF", self.candidate.supplier_sku or self.candidate.supplier_reference or "Missing")

        # Category display
        cat_display = f"{self.candidate.destination_category_name or 'Souris'} (ID #{self.candidate.destination_category_id or 'Auto'})"
        add_summary_item("DESTINATION CATEGORY", cat_display, COLOR_CYAN)

        summary_row.addStretch()
        hf_layout.addLayout(summary_row)
        main_layout.addWidget(header_frame)

        # 2. Main Tabs
        tabs = QTabWidget()

        # Tab 1: Product Short Description / Fiche Technique (HIGHEST PRIORITY)
        tab_short = QWidget()
        ts_layout = QVBoxLayout(tab_short)
        ts_info = QLabel("Product Short Description (Extracted from supplier Fiche Technique):")
        ts_info.setStyleSheet("font-weight: 600; color: #0F172A;")
        ts_layout.addWidget(ts_info)

        self.short_desc_view = QTextEdit()
        short_content = (
            self.candidate.cleaned_short_description or
            self.candidate.short_description or
            '<p style="color:red;"><i>⚠ No Fiche Technique extracted from supplier page.</i></p>'
        )
        self.short_desc_view.setHtml(short_content)
        self.short_desc_view.document().setModified(False)
        self.short_desc_view.textChanged.connect(self._on_short_changed)
        ts_layout.addWidget(self.short_desc_view)
        tabs.addTab(tab_short, "Short Description (Fiche Technique)")

        # Tab 2: Full Product Description
        tab_full = QWidget()
        tf_layout = QVBoxLayout(tab_full)
        tf_info = QLabel("Full Product Description (Cleaned of competitor names):")
        tf_info.setStyleSheet("font-weight: 600; color: #0F172A;")
        tf_layout.addWidget(tf_info)

        self.full_desc_view = QTextEdit()
        full_content = (
            self.candidate.cleaned_description or
            self.candidate.description or
            "<i>No full description extracted.</i>"
        )
        self.full_desc_view.setHtml(full_content)
        self.full_desc_view.document().setModified(False)
        self.full_desc_view.textChanged.connect(self._on_full_changed)
        tf_layout.addWidget(self.full_desc_view)
        tabs.addTab(tab_full, "Full Product Description")

        # Tab 3: Yoast SEO (Focus Keyphrase & Meta Description)
        tab_seo = QWidget()
        tseo_layout = QVBoxLayout(tab_seo)
        tseo_layout.setSpacing(10)

        tseo_info = QLabel("Yoast SEO Fields (Focus Keyphrase & SERP Meta Description):")
        tseo_info.setStyleSheet("font-weight: 600; color: #0F172A;")
        tseo_layout.addWidget(tseo_info)

        # Focus Keyphrase Input
        tseo_layout.addWidget(QLabel("Yoast Focus Keyphrase (Target search keywords, 2-4 words):"))
        self.focus_kw_edit = QLineEdit(self.candidate.focus_keyphrase)
        tseo_layout.addWidget(self.focus_kw_edit)

        # SEO Title Input
        tseo_layout.addWidget(QLabel("Yoast SEO Title (Google search title, 50-60 chars):"))
        self.seo_title_edit = QLineEdit(self.candidate.seo_title or "")
        tseo_layout.addWidget(self.seo_title_edit)

        # Meta Description Input
        md_header_row = QHBoxLayout()
        md_header_row.addWidget(QLabel("Yoast Meta Description (Google snippet preview):"))
        md_header_row.addStretch()
        self.char_count_lbl = QLabel("")
        md_header_row.addWidget(self.char_count_lbl)
        tseo_layout.addLayout(md_header_row)

        self.meta_desc_edit = QTextEdit()
        self.meta_desc_edit.setText(self.candidate.meta_description)
        self.meta_desc_edit.textChanged.connect(self.update_char_counter)
        self.meta_desc_edit.setMaximumHeight(90)
        tseo_layout.addWidget(self.meta_desc_edit)
        self.update_char_counter()

        # SEO Save Capability Banner
        seo_banner = QLabel("✓ Verified Yoast SEO Integration: Fields are mapped to WooCommerce REST API (_yoast_wpseo_focuskw & _yoast_wpseo_metadesc) and verified upon import.")
        seo_banner.setStyleSheet("color: #059669; font-size: 11px; padding: 6px; background: #ECFDF5; border-radius: 4px;")
        tseo_layout.addWidget(seo_banner)
        tseo_layout.addStretch()

        tabs.addTab(tab_seo, "Yoast SEO Metadata")

        # Tab 4: Specifications & Attributes Table
        tab_specs = QWidget()
        tspec_layout = QVBoxLayout(tab_specs)
        specs_table = QTableWidget()
        specs = self.candidate.specifications or {}
        specs_table.setColumnCount(2)
        specs_table.setHorizontalHeaderLabels(["Attribute / Characteristic", "Extracted Value"])
        specs_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        specs_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        specs_table.setRowCount(len(specs))

        for row, (k, v) in enumerate(specs.items()):
            specs_table.setItem(row, 0, QTableWidgetItem(str(k)))
            specs_table.setItem(row, 1, QTableWidgetItem(str(v)))

        tspec_layout.addWidget(specs_table)
        tabs.addTab(tab_specs, f"Specifications ({len(specs)})")

        # Tab 5: Category & Verification Details
        tab_verif = QWidget()
        tv_layout = QVBoxLayout(tab_verif)
        tv_info = QTextEdit()
        tv_info.setReadOnly(True)

        verif_text = f"""
        <h3>Category & System Verification</h3>
        <b>Destination Category URL:</b> {self.candidate.destination_category_url or 'Not specified'}<br>
        <b>Verified WooCommerce Category ID:</b> <code>{self.candidate.destination_category_id or 'Auto-resolving on import'}</code><br>
        <b>Destination Category Name:</b> {self.candidate.destination_category_name or 'Souris'}<br>
        <b>Supplier Product URL:</b> <a href="{self.candidate.supplier_product_url}">{self.candidate.supplier_product_url}</a><br>
        <b>Pricing Rule Applied:</b> {self.candidate.pricing_rule_applied or 'None'}<br>
        <b>Match Status:</b> {self.candidate.pixatech_match_status}<br>
        <hr>
        <b>Review Warnings / Reasons:</b><br>
        """
        if self.candidate.review_reasons:
            for r in self.candidate.review_reasons:
                verif_text += f"- <span style='color:#D97706;'>{r}</span><br>"
        else:
            verif_text += "<span style='color:#059669;'>✓ No warnings or review flags. Product is fully verified and ready for import.</span><br>"

        tv_info.setHtml(verif_text)
        tv_layout.addWidget(tv_info)
        tabs.addTab(tab_verif, "Category & Verification Details")

        main_layout.addWidget(tabs, 1)

        # 3. Footer Action Buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        self.btn_cancel = QPushButton(" Close")
        self.btn_cancel.setIcon(get_icon("x", color=COLOR_TEXT_PRIMARY, size=14))
        self.btn_cancel.setProperty("class", "secondaryBtn")
        self.btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_cancel)

        self.btn_approve = QPushButton(" Approve Product for Import")
        self.btn_approve.setIcon(get_icon("check", color="#FFFFFF", size=14))
        self.btn_approve.setProperty("class", "successBtn")
        self.btn_approve.clicked.connect(self.approve_product)
        btn_row.addWidget(self.btn_approve)

        main_layout.addLayout(btn_row)

    def _on_short_changed(self):
        self._short_changed = True

    def _on_full_changed(self):
        self._full_changed = True

    def update_char_counter(self):
        length = len(self.meta_desc_edit.toPlainText().strip())
        color = "#059669" if (120 <= length <= 160) else ("#D97706" if length < 120 else "#DC2626")
        self.char_count_lbl.setText(f"{length} / 160 characters")
        self.char_count_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {color};")

    def approve_product(self):
        # Save any user edits from the UI
        self.candidate.focus_keyphrase = self.focus_kw_edit.text().strip()
        self.candidate.seo_title = self.seo_title_edit.text().strip()
        self.candidate.meta_description = self.meta_desc_edit.toPlainText().strip()

        # Only update descriptions if user explicitly modified the text in the preview;
        # otherwise preserve the original pristine extracted/cleaned HTML.
        # If user did modify, sanitize with strip_unwanted_css to never inject Qt's <style> block.
        if self._short_changed or self.short_desc_view.document().isModified():
            cleaned_short = strip_unwanted_css(self.short_desc_view.toHtml())
            self.candidate.short_description = cleaned_short
            self.candidate.cleaned_short_description = cleaned_short
        else:
            self.candidate.short_description = strip_unwanted_css(self.candidate.short_description)
            self.candidate.cleaned_short_description = strip_unwanted_css(self.candidate.cleaned_short_description)

        if self._full_changed or self.full_desc_view.document().isModified():
            cleaned_full = strip_unwanted_css(self.full_desc_view.toHtml())
            self.candidate.description = cleaned_full
            self.candidate.cleaned_description = cleaned_full
        else:
            self.candidate.description = strip_unwanted_css(self.candidate.description)
            self.candidate.cleaned_description = strip_unwanted_css(self.candidate.cleaned_description)

        self.approved = True
        self.candidate.selected = True
        self.candidate.review_status = "approved"
        self.accept()
