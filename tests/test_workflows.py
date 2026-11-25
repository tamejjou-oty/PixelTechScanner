"""
End-to-end integration tests for Import and Update workflows.
"""

import os
import pytest
from unittest.mock import MagicMock
from core.import_engine import ImportEngine
from core.update_engine import UpdateEngine
from database.database_manager import DatabaseManager
from database.models import CategoryPricingRule, TrackedProduct, ScrapedCandidate

TEST_DB_PATH = r"D:\PixelTechScanner\backups\test_workflow.db"


@pytest.fixture
def workflow_db():
    if os.path.exists(TEST_DB_PATH):
        try:
            os.remove(TEST_DB_PATH)
        except Exception:
            pass
    db = DatabaseManager(db_path=TEST_DB_PATH)
    # Add Souris 50 MAD rule
    db.save_pricing_rule(CategoryPricingRule(
        supplier_name="SupplierA",
        supplier_category_url="https://suppliera.example/product-category/peripheriques/souris/",
        pixatech_category_url="https://pixatech.ma/product-category/image-son/peripheriques/souris/",
        pricing_mode="fixed",
        margin_value=50.0,
        is_active=True
    ))
    yield db
    if os.path.exists(TEST_DB_PATH):
        try:
            os.remove(TEST_DB_PATH)
        except Exception:
            pass


def test_end_to_end_import_workflow(workflow_db):
    # Mock WooCommerce client
    mock_woo = MagicMock()
    mock_woo.is_configured.return_value = True
    mock_woo.get_products_in_category.return_value = []
    mock_woo.create_product.return_value = (True, 9991, "Product created", {"category_verified": True, "seo_verified": True})

    # Mock supplier so tests don't require external network
    mock_supplier = MagicMock()
    def fake_extract(c):
        c.specifications = {"Marque": "MSI", "DPI": "8000"}
        c.brand = "MSI"
        return c
    mock_supplier.extract_product_details.side_effect = fake_extract

    import_eng = ImportEngine(database_manager=workflow_db, woocommerce_client=mock_woo)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("core.import_engine.get_supplier", lambda name: mock_supplier)

        # 1. Candidate discovered from scan
        cand = ScrapedCandidate(
            title="MSI VERSA 300 Wireless",
            supplier_name="SupplierA",
            supplier_product_url="https://suppliera.example/product/msi-versa-300-wireless/",
            supplier_price=239.0,
            availability="in_stock",
            supplier_sku="4711377245920",
            supplier_reference="4711377245920",
            description="Achetez chez SupplierA cette souris de haute précision.",
            selected=True,
            destination_category_url="https://pixatech.ma/product-category/image-son/peripheriques/souris/",
            destination_category_id=45
        )

        # 2. Extract & clean description
        detailed = import_eng.extract_candidate_details(cand)
        assert "Achetez chez Pixatech" in detailed.cleaned_description
        assert detailed.proposed_pixatech_price == 289.0  # 239 + 50 MAD

        # 3. User approves import
        imported, failed, errors, op_id = import_eng.import_approved_candidates([detailed], user_approved=True)
        assert imported == 1
        assert failed == 0

        # 4. Product must be in SQLite tracked products
        tracked = workflow_db.get_tracked_product_by_url("https://suppliera.example/product/msi-versa-300-wireless/")
        assert tracked is not None
        assert tracked.woo_product_id == 9991
        assert tracked.last_pixatech_price == 289.0
        assert tracked.last_supplier_price == 239.0

        # 5. Duplicate check for same URL should now detect it
        cand_dup = ScrapedCandidate(
            title="MSI VERSA 300 Wireless Copy",
            supplier_name="SupplierA",
            supplier_product_url="https://suppliera.example/product/msi-versa-300-wireless/"
        )
        is_dup, mtype, expl, _ = import_eng.comparison.dup_detector.check_duplicate(cand_dup)
        assert is_dup is True
        assert mtype == "exact_url"


def test_end_to_end_update_workflow(workflow_db):
    mock_woo = MagicMock()
    mock_woo.is_configured.return_value = True
    mock_woo.update_product_price.return_value = (True, "Price updated")

    update_eng = UpdateEngine(database_manager=workflow_db, woocommerce_client=mock_woo)

    # 1. Add existing tracked product to SQLite
    tp = TrackedProduct(
        woo_product_id=8881,
        woo_sku="MSI-M916",
        title="Redragon M916 LIT",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/redragon-m916-lit-1k-wireless/",
        supplier_category_url="https://suppliera.example/product-category/peripheriques/souris/",
        pixatech_category_url="https://pixatech.ma/product-category/image-son/peripheriques/souris/",
        last_supplier_price=199.0,
        last_pixatech_price=249.0,
        last_availability="in_stock"
    )
    tp_id = workflow_db.save_tracked_product(tp)
    tp.id = tp_id

    # 2. Mock supplier returning price change: 199 -> 219 MAD
    mock_supplier = MagicMock()
    mock_supplier.verify_price_and_stock.return_value = (219.0, "in_stock", 200)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("core.update_engine.get_supplier", lambda name: mock_supplier)
        results, op_id = update_eng.verify_tracked_products([tp])

    assert len(results) == 1
    res = results[0]
    assert res["current_supplier_price"] == 219.0
    assert res["proposed_pixatech_price"] == 269.0  # 219 + 50 MAD
    assert res["price_diff"] == 20.0
    assert res["review_status"] == "change_detected"

    # 3. User approves price update
    res["selected"] = True
    updated, failed, errors, _ = update_eng.apply_approved_updates([res], user_approved=True)
    assert updated == 1
    assert failed == 0

    # 4. Check that SQLite tracked product was updated
    updated_tp = workflow_db.get_tracked_product_by_woo_id(8881)
    assert updated_tp.last_supplier_price == 219.0
    assert updated_tp.last_pixatech_price == 269.0
