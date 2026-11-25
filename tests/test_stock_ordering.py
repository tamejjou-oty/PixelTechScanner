"""
Unit tests for Stock Ordering Engine.
Verifies early stopping on first confirmed 'Rupture de stock', refusal to stop on unknown/errors,
and safeguards for tracked products.
"""

import pytest
from core.stock_engine import StockOrderingEngine
from database.models import ScrapedCandidate, TrackedProduct


def test_confirmed_in_stock_does_not_stop():
    engine = StockOrderingEngine()
    cand = ScrapedCandidate(
        title="MSI VERSA 300",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/msi-versa-300-wireless/",
        availability="in_stock"
    )
    should_stop, reason = engine.should_stop_category_scan(
        current_candidate=cand,
        supplier_name="SupplierA",
        category_url="https://suppliera.example/product-category/peripheriques/souris/",
        stop_enabled=True
    )
    assert should_stop is False
    assert reason is None


def test_first_confirmed_out_of_stock_triggers_early_stop():
    """Positive confirmation of Rupture de stock triggers early stop."""
    engine = StockOrderingEngine()
    cand = ScrapedCandidate(
        title="Out of Stock Mouse",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/out-of-stock-mouse/",
        availability="out_of_stock"
    )
    should_stop, reason = engine.should_stop_category_scan(
        current_candidate=cand,
        supplier_name="SupplierA",
        category_url="https://suppliera.example/product-category/peripheriques/souris/",
        stop_enabled=True
    )
    assert should_stop is True
    assert "Confirmed 'Rupture de stock'" in reason


def test_unknown_stock_never_triggers_early_stop():
    """Unknown availability, missing labels, or network errors MUST NOT trigger early stop."""
    engine = StockOrderingEngine()
    cand = ScrapedCandidate(
        title="Ambiguous Stock Item",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/ambiguous-mouse/",
        availability="unknown"
    )
    should_stop, reason = engine.should_stop_category_scan(
        current_candidate=cand,
        supplier_name="SupplierA",
        category_url="https://suppliera.example/product-category/peripheriques/souris/",
        stop_enabled=True
    )
    assert should_stop is False
    assert reason is None


def test_stop_disabled_when_category_ordering_unvalidated():
    """If a category ordering rule is disabled/unvalidated, full scan must continue."""
    engine = StockOrderingEngine()
    cat_url = "https://suppliera.example/product-category/special-unordered/"
    engine.set_ordering_rule_validated("SupplierA", cat_url, validated=False)

    cand = ScrapedCandidate(
        title="Out of Stock Item",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/item-1/",
        availability="out_of_stock"
    )
    should_stop, reason = engine.should_stop_category_scan(
        current_candidate=cand,
        supplier_name="SupplierA",
        category_url=cat_url,
        stop_enabled=True
    )
    assert should_stop is False


def test_special_rule_for_update_products():
    """Tracked products update must NOT early-stop unless proven in category order."""
    engine = StockOrderingEngine()
    tracked = [
        TrackedProduct(id=1, title="Mouse A", last_availability="in_stock"),
        TrackedProduct(id=2, title="Mouse B", last_availability="out_of_stock"),
        TrackedProduct(id=3, title="Mouse C", last_availability="in_stock"),
    ]
    # Default unordered
    assert engine.can_apply_early_stop_to_tracked(tracked, is_category_ordered=False) is False
    # Explicit ordered
    assert engine.can_apply_early_stop_to_tracked(tracked, is_category_ordered=True) is True
