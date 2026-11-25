"""
Unit tests for DuplicateDetector.
Verifies URL, SKU, Reference, and Normalized Title matching.
"""

import pytest
from core.duplicate_detector import DuplicateDetector
from database.models import ScrapedCandidate, TrackedProduct


class MockDBDuplicate:
    def __init__(self, tracked=None):
        self.tracked = tracked or []

    def get_tracked_product_by_url(self, url: str):
        for tp in self.tracked:
            if tp.supplier_product_url.rstrip("/") == url.rstrip("/"):
                return tp
        return None

    def get_tracked_product_by_sku(self, sku: str):
        for tp in self.tracked:
            if (tp.woo_sku and tp.woo_sku.upper() == sku.upper()) or \
               (tp.supplier_sku and tp.supplier_sku.upper() == sku.upper()) or \
               (tp.supplier_reference and tp.supplier_reference.upper() == sku.upper()):
                return tp
        return None


def test_matching_supplier_url():
    """Identifies duplicate when supplier URL is already in tracked products."""
    tp = TrackedProduct(
        id=1,
        woo_product_id=101,
        title="Logitech G Pro",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/logitech-g-pro/"
    )
    detector = DuplicateDetector(database_manager=MockDBDuplicate([tp]))
    cand = ScrapedCandidate(
        title="Logitech G Pro X",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/logitech-g-pro/"
    )
    is_dup, match_type, expl, rec = detector.check_duplicate(cand)
    assert is_dup is True
    assert match_type == "exact_url"
    assert "URL match" in expl


def test_matching_sku_in_store():
    """Identifies duplicate when SKU matches existing WooCommerce store SKU."""
    detector = DuplicateDetector(database_manager=MockDBDuplicate([]))
    cand = ScrapedCandidate(
        title="MSI Mouse",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/msi-mouse-new/",
        supplier_sku="MSI-M916"
    )
    store_products = [
        {"id": 55, "name": "MSI Gaming Mouse", "sku": "MSI-M916"}
    ]
    is_dup, match_type, expl, rec = detector.check_duplicate(cand, existing_woo_products=store_products)
    assert is_dup is True
    assert match_type == "exact_sku"
    assert rec["id"] == 55


def test_matching_reference_in_store():
    """Identifies duplicate when supplier reference matches WooCommerce SKU."""
    detector = DuplicateDetector(database_manager=MockDBDuplicate([]))
    cand = ScrapedCandidate(
        title="Razer DeathAdder",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/razer-da-1/",
        supplier_reference="4711377245920"
    )
    store_products = [
        {"id": 88, "name": "Razer DeathAdder V3", "sku": "4711377245920"}
    ]
    is_dup, match_type, expl, rec = detector.check_duplicate(cand, existing_woo_products=store_products)
    assert is_dup is True
    assert match_type == "exact_reference"


def test_normalized_title_match():
    """Identifies duplicate when normalized titles match exactly."""
    detector = DuplicateDetector(database_manager=MockDBDuplicate([]))
    cand = ScrapedCandidate(
        title="MSI VERSA 300 Wireless - Black Edition",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/msi-versa-300-wireless-black/"
    )
    store_products = [
        {"id": 99, "name": "msi versa 300 wireless black edition", "sku": "PIXA-99"}
    ]
    is_dup, match_type, expl, rec = detector.check_duplicate(cand, existing_woo_products=store_products)
    assert is_dup is True
    assert match_type == "title_match"


def test_no_duplicate_detected():
    """Confirms no duplicate for genuinely new product."""
    detector = DuplicateDetector(database_manager=MockDBDuplicate([]))
    cand = ScrapedCandidate(
        title="Brand New Mouse Never Seen",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/brand-new-mouse/",
        supplier_sku="NEW-1234",
        supplier_reference="REF-999"
    )
    is_dup, match_type, expl, rec = detector.check_duplicate(cand, existing_woo_products=[])
    assert is_dup is False
    assert match_type == "none"
