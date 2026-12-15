"""
Unit tests for WooCommerceClient using mocked API responses.
Verifies connection, read-only category/product queries, approval guards on writes, and error handling.
"""

import pytest
from unittest.mock import MagicMock, patch
from core.woo_client import WooCommerceClient


def test_unconfigured_client_blocks_calls():
    client = WooCommerceClient()
    assert client.is_configured() is False
    ok, msg, _ = client.test_connection()
    assert ok is False
    assert "missing" in msg.lower()


def test_test_connection_success(monkeypatch):
    client = WooCommerceClient(
        store_url="https://yourstore.example",
        consumer_key="ck_test12345678901234567890",
        consumer_secret="cs_test12345678901234567890"
    )
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "environment": {
            "site_title": "YourBrand Test Store",
            "version": "8.9.0",
            "wp_version": "6.5.3"
        }
    }
    monkeypatch.setattr(client.session, "get", lambda *args, **kwargs: mock_resp)

    ok, msg, info = client.test_connection()
    assert ok is True
    assert "v8.9.0" in msg
    assert info["site_title"] == "YourBrand Test Store"


def test_get_categories_pagination(monkeypatch):
    client = WooCommerceClient("https://yourstore.example", "ck_test", "cs_test")

    def mock_get(url, **kwargs):
        resp = MagicMock()
        resp.status_code = 200
        page = kwargs.get("params", {}).get("page", 1)
        if page == 1:
            resp.json.return_value = [{"id": 1, "name": "Souris"}, {"id": 2, "name": "Claviers"}]
        else:
            resp.json.return_value = []
        return resp

    monkeypatch.setattr(client.session, "get", mock_get)
    cats = client.get_categories(per_page=2)
    assert len(cats) == 2
    assert cats[0]["name"] == "Souris"


def test_create_product_requires_user_approval():
    client = WooCommerceClient("https://yourstore.example", "ck_test", "cs_test")
    # Calling with user_approved=False must immediately block
    success, new_id, msg, verif = client.create_product({"name": "Test Mouse", "categories": [{"id": 227}]}, user_approved=False)
    assert success is False
    assert new_id is None
    assert "approval is required" in msg


def test_create_product_with_approval(monkeypatch):
    client = WooCommerceClient("https://yourstore.example", "ck_test", "cs_test")
    mock_resp = MagicMock()
    mock_resp.status_code = 201
    mock_resp.json.return_value = {
        "id": 1234,
        "name": "Approved Mouse",
        "categories": [{"id": 227}],
        "meta_data": [
            {"key": "_yoast_wpseo_focuskw", "value": "Test Mouse"},
            {"key": "_yoast_wpseo_metadesc", "value": "Test Meta Description"}
        ]
    }
    monkeypatch.setattr(client.session, "post", lambda *args, **kwargs: mock_resp)
    # Also mock get_product_by_id for read-back verification
    monkeypatch.setattr(client, "get_product_by_id", lambda pid: mock_resp.json())

    payload = {
        "name": "Approved Mouse",
        "categories": [{"id": 227}],
        "meta_data": [
            {"key": "_yoast_wpseo_focuskw", "value": "Test Mouse"},
            {"key": "_yoast_wpseo_metadesc", "value": "Test Meta Description"}
        ]
    }
    success, new_id, msg, verif = client.create_product(payload, user_approved=True)
    assert success is True
    assert new_id == 1234
    assert verif["category_verified"] is True


def test_update_price_requires_user_approval():
    client = WooCommerceClient("https://yourstore.example", "ck_test", "cs_test")
    success, msg = client.update_product_price(product_id=1234, new_price=289.0, user_approved=False)
    assert success is False
    assert "approval is required" in msg


def test_update_price_with_approval(monkeypatch):
    client = WooCommerceClient("https://yourstore.example", "ck_test", "cs_test")
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"id": 1234, "regular_price": "289.00"}
    monkeypatch.setattr(client.session, "put", lambda *args, **kwargs: mock_resp)

    success, msg = client.update_product_price(product_id=1234, new_price=289.0, user_approved=True)
    assert success is True
    assert "289.00 MAD" in msg
