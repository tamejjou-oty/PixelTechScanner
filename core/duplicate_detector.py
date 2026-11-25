"""
Duplicate Detection Engine for PixelTech Scanner.
Prevents duplicate product imports by verifying WooCommerce SKUs, supplier URLs,
supplier references, and normalized product titles.
"""

import re
from typing import Optional, Tuple, Dict, Any, List
from database.models import TrackedProduct, ScrapedCandidate
from database.database_manager import db_manager
from core.logging_manager import logger


class DuplicateDetector:
    """Detects potential duplicate products between scraped candidates and existing stores/records."""

    def __init__(self, database_manager=None):
        self.db = database_manager or db_manager

    @staticmethod
    def normalize_title(title: str) -> str:
        """Normalizes a product title by lowercasing and removing special punctuation/extra spaces."""
        if not title:
            return ""
        # Lowercase
        norm = title.lower()
        # Remove accents
        import unicodedata
        norm = ''.join(c for c in unicodedata.normalize('NFD', norm) if unicodedata.category(c) != 'Mn')
        # Remove all non-alphanumeric punctuation (replace with spaces so words don't merge)
        norm = re.sub(r"[^\w\s]", " ", norm)
        # Collapse multiple spaces
        norm = re.sub(r"\s+", " ", norm).strip()
        return norm

    def check_duplicate(
        self,
        candidate: ScrapedCandidate,
        existing_woo_products: Optional[List[Dict[str, Any]]] = None
    ) -> Tuple[bool, str, str, Optional[Dict[str, Any]]]:
        """
        Checks candidate against database tracked products and WooCommerce store products.
        
        Returns:
            Tuple of:
            - is_duplicate (bool)
            - match_type ('none', 'exact_url', 'exact_sku', 'exact_reference', 'title_match')
            - explanation (str)
            - matched_record (Optional dict with record details)
        """
        # 1. Check SQLite tracked products by supplier URL
        if candidate.supplier_product_url:
            clean_url = candidate.supplier_product_url.strip().rstrip("/")
            match_tp = self.db.get_tracked_product_by_url(clean_url + "/") or self.db.get_tracked_product_by_url(clean_url)
            if match_tp:
                return (
                    True,
                    "exact_url",
                    f"Product already tracked with WooCommerce ID: {match_tp.woo_product_id or 'Pending'} (URL match)",
                    match_tp.to_dict()
                )

        # 2. Check SQLite tracked products by SKU or Reference
        identifiers_to_check = [i for i in [candidate.supplier_sku, candidate.supplier_reference] if i]
        for ident in identifiers_to_check:
            match_tp = self.db.get_tracked_product_by_sku(ident)
            if match_tp:
                return (
                    True,
                    "exact_sku",
                    f"Product already tracked with matching SKU/Reference '{ident}' (Woo ID: {match_tp.woo_product_id or 'Pending'})",
                    match_tp.to_dict()
                )

        # 3. Check against live WooCommerce store products if provided
        if existing_woo_products:
            cand_norm_title = self.normalize_title(candidate.title)
            cand_sku = (candidate.supplier_sku or "").strip().upper()
            cand_ref = (candidate.supplier_reference or "").strip().upper()

            for wp in existing_woo_products:
                woo_sku = (wp.get("sku") or "").strip().upper()
                woo_id = wp.get("id")
                woo_title = wp.get("name") or wp.get("title") or ""
                woo_norm_title = self.normalize_title(woo_title)

                # Direct SKU match
                if woo_sku and cand_sku and woo_sku == cand_sku:
                    return (
                        True,
                        "exact_sku",
                        f"WooCommerce store already contains product with SKU '{woo_sku}' (ID #{woo_id})",
                        wp
                    )

                # Reference match in SKU
                if woo_sku and cand_ref and woo_sku == cand_ref:
                    return (
                        True,
                        "exact_reference",
                        f"WooCommerce SKU matches supplier reference '{cand_ref}' (ID #{woo_id})",
                        wp
                    )

                # Normalized Title Exact Match
                if cand_norm_title and woo_norm_title and cand_norm_title == woo_norm_title:
                    return (
                        True,
                        "title_match",
                        f"WooCommerce store already contains product with identical title: '{woo_title}' (ID #{woo_id})",
                        wp
                    )

        return False, "none", "No duplicate detected.", None


duplicate_detector = DuplicateDetector()
