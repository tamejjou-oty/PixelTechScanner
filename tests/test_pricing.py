"""
Unit tests for PricingEngine.
Verifies fixed margin, percentage margin, rule priority, missing rule handling, and rounding.
"""

import pytest
from core.pricing_engine import PricingEngine
from database.models import CategoryPricingRule, ScrapedCandidate


class MockDB:
    def __init__(self, rules=None):
        self.rules = rules or []

    def list_pricing_rules(self):
        return self.rules

    def find_matching_rule(self, supplier_name: str, supplier_category_url=None, shop_category_url=None):
        active = [r for r in self.rules if r.is_active and r.supplier_name.lower() == supplier_name.lower()]
        # Exact match
        if supplier_category_url and shop_category_url:
            for r in active:
                if r.supplier_category_url.rstrip("/") == supplier_category_url.rstrip("/") and \
                   r.shop_category_url.rstrip("/") == shop_category_url.rstrip("/"):
                    return r
        if supplier_category_url:
            for r in active:
                if r.supplier_category_url.rstrip("/") == supplier_category_url.rstrip("/"):
                    return r
        return None


def test_fixed_margin_calculation():
    """SupplierA Souris approved rule: 239 MAD + 50 MAD = 289 MAD."""
    rule = CategoryPricingRule(
        id=1,
        supplier_name="SupplierA",
        supplier_category_url="https://suppliera.example/product-category/peripheriques/souris/",
        shop_category_url="https://yourstore.example/product-category/image-son/peripheriques/souris/",
        pricing_mode="fixed",
        margin_value=50.0,
        is_active=True
    )
    engine = PricingEngine(database_manager=MockDB([rule]))
    price, desc, matched_rule = engine.calculate_price(
        supplier_price=239.0,
        supplier_name="SupplierA",
        supplier_category_url="https://suppliera.example/product-category/peripheriques/souris/",
        shop_category_url="https://yourstore.example/product-category/image-son/peripheriques/souris/"
    )
    assert price == 289.00
    assert "Fixed Margin (+50.00 MAD)" in desc
    assert matched_rule.id == 1


def test_percentage_margin_calculation():
    """Percentage margin: 200 MAD + 20% = 240 MAD."""
    rule = CategoryPricingRule(
        id=2,
        supplier_name="SupplierB",
        supplier_category_url="https://supplierb.example/13-souris",
        shop_category_url="https://yourstore.example/product-category/image-son/peripheriques/souris/",
        pricing_mode="percentage",
        margin_value=20.0,
        is_active=True
    )
    engine = PricingEngine(database_manager=MockDB([rule]))
    price, desc, matched_rule = engine.calculate_price(
        supplier_price=200.0,
        supplier_name="SupplierB",
        supplier_category_url="https://supplierb.example/13-souris",
        shop_category_url="https://yourstore.example/product-category/image-son/peripheriques/souris/"
    )
    assert price == 240.00
    assert "Percentage Margin (+20.0%)" in desc


def test_most_specific_category_rule_priority():
    """More specific category rule takes priority over a generic rule."""
    generic_rule = CategoryPricingRule(
        id=10,
        supplier_name="SupplierA",
        supplier_category_url="https://suppliera.example/product-category/peripheriques/",
        shop_category_url="https://yourstore.example/product-category/peripheriques/",
        pricing_mode="fixed",
        margin_value=30.0,
        is_active=True
    )
    specific_rule = CategoryPricingRule(
        id=11,
        supplier_name="SupplierA",
        supplier_category_url="https://suppliera.example/product-category/peripheriques/souris/",
        shop_category_url="https://yourstore.example/product-category/image-son/peripheriques/souris/",
        pricing_mode="fixed",
        margin_value=50.0,
        is_active=True
    )
    engine = PricingEngine(database_manager=MockDB([generic_rule, specific_rule]))
    price, desc, matched_rule = engine.calculate_price(
        supplier_price=100.0,
        supplier_name="SupplierA",
        supplier_category_url="https://suppliera.example/product-category/peripheriques/souris/",
        shop_category_url="https://yourstore.example/product-category/image-son/peripheriques/souris/"
    )
    assert price == 150.00
    assert matched_rule.id == 11


def test_missing_pricing_rule_handling():
    """When no rule applies, candidate must not get an invented margin and must be flagged Needs Review."""
    engine = PricingEngine(database_manager=MockDB([]))
    cand = ScrapedCandidate(
        title="Gaming Keyboard",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/keyboard-1/",
        supplier_price=300.0,
        review_status="ready"
    )
    engine.apply_pricing_to_candidate(
        candidate=cand,
        supplier_category_url="https://suppliera.example/product-category/claviers/",
        shop_category_url="https://yourstore.example/product-category/claviers/"
    )
    assert cand.proposed_shop_price is None
    assert cand.review_status == "needs_review"
    assert any("Missing applicable category pricing rule" in r for r in cand.review_reasons)


def test_invalid_supplier_price_handling():
    """Negative, zero, or None supplier prices must return None without crashing."""
    engine = PricingEngine(database_manager=MockDB([]))
    for invalid in [None, 0, -50.0]:
        price, reason, _ = engine.calculate_price(
            supplier_price=invalid,
            supplier_name="SupplierA"
        )
        assert price is None
        assert "Invalid supplier price" in reason


def test_rounding_behavior():
    """Ensures 2-decimal rounding."""
    rule = CategoryPricingRule(
        id=3,
        supplier_name="SupplierA",
        supplier_category_url="https://suppliera.example/cat/",
        shop_category_url="https://yourstore.example/cat/",
        pricing_mode="percentage",
        margin_value=17.333,
        is_active=True
    )
    engine = PricingEngine(database_manager=MockDB([rule]))
    price, _, _ = engine.calculate_price(199.99, "SupplierA", "https://suppliera.example/cat/", "https://yourstore.example/cat/")
    assert price == round(199.99 * 1.17333, 2)
