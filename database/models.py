"""
Data models and representations for PixelTech Scanner.
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List
from datetime import datetime


@dataclass
class TrackedProduct:
    id: Optional[int] = None
    woo_product_id: Optional[int] = None
    woo_sku: Optional[str] = None
    title: str = ""
    supplier_name: str = ""
    supplier_product_url: str = ""
    supplier_sku: Optional[str] = None
    supplier_reference: Optional[str] = None
    supplier_category_url: Optional[str] = None
    pixatech_category_url: Optional[str] = None
    pixatech_category_id: Optional[int] = None
    pricing_rule_id: Optional[int] = None
    last_supplier_price: Optional[float] = None
    last_pixatech_price: Optional[float] = None
    last_availability: Optional[str] = "unknown"  # in_stock, out_of_stock, unknown
    last_scan_date: Optional[str] = None
    tracking_status: str = "active"  # active, paused, archived
    raw_data: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "woo_product_id": self.woo_product_id,
            "woo_sku": self.woo_sku,
            "title": self.title,
            "supplier_name": self.supplier_name,
            "supplier_product_url": self.supplier_product_url,
            "supplier_sku": self.supplier_sku,
            "supplier_reference": self.supplier_reference,
            "supplier_category_url": self.supplier_category_url,
            "pixatech_category_url": self.pixatech_category_url,
            "pixatech_category_id": self.pixatech_category_id,
            "pricing_rule_id": self.pricing_rule_id,
            "last_supplier_price": self.last_supplier_price,
            "last_pixatech_price": self.last_pixatech_price,
            "last_availability": self.last_availability,
            "last_scan_date": self.last_scan_date,
            "tracking_status": self.tracking_status,
            "raw_data": self.raw_data,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class PriceStockHistory:
    id: Optional[int] = None
    tracked_product_id: Optional[int] = None
    supplier_price: Optional[float] = None
    pixatech_price: Optional[float] = None
    proposed_pixatech_price: Optional[float] = None
    availability: Optional[str] = "unknown"
    verification_timestamp: Optional[str] = None
    supplier_page_status: Optional[int] = 200
    scan_result: Optional[str] = "success"  # success, price_changed, stock_changed, error
    price_rule_used: Optional[str] = None
    operation_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "tracked_product_id": self.tracked_product_id,
            "supplier_price": self.supplier_price,
            "pixatech_price": self.pixatech_price,
            "proposed_pixatech_price": self.proposed_pixatech_price,
            "availability": self.availability,
            "verification_timestamp": self.verification_timestamp,
            "supplier_page_status": self.supplier_page_status,
            "scan_result": self.scan_result,
            "price_rule_used": self.price_rule_used,
            "operation_id": self.operation_id,
        }


@dataclass
class CategoryPricingRule:
    id: Optional[int] = None
    supplier_name: str = ""
    supplier_category_url: str = ""
    pixatech_category_url: str = ""
    pixatech_category_id: Optional[int] = None
    pricing_mode: str = "fixed"  # 'fixed' (MAD) or 'percentage'
    margin_value: float = 0.0
    stock_ordering_validated: bool = True
    is_active: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "supplier_name": self.supplier_name,
            "supplier_category_url": self.supplier_category_url,
            "pixatech_category_url": self.pixatech_category_url,
            "pixatech_category_id": self.pixatech_category_id,
            "pricing_mode": self.pricing_mode,
            "margin_value": self.margin_value,
            "stock_ordering_validated": self.stock_ordering_validated,
            "is_active": self.is_active,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class ReviewQueueItem:
    id: Optional[int] = None
    product_title: str = ""
    supplier_name: str = ""
    supplier_product_url: str = ""
    supplier_sku: Optional[str] = None
    supplier_reference: Optional[str] = None
    supplier_price: Optional[float] = None
    reason: str = ""  # missing_sku, missing_reference, uncertain_duplicate, etc.
    details: Optional[str] = None  # JSON string
    status: str = "pending"  # pending, approved, rejected, resolved
    created_at: Optional[str] = None
    resolved_at: Optional[str] = None
    operation_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "product_title": self.product_title,
            "supplier_name": self.supplier_name,
            "supplier_product_url": self.supplier_product_url,
            "supplier_sku": self.supplier_sku,
            "supplier_reference": self.supplier_reference,
            "supplier_price": self.supplier_price,
            "reason": self.reason,
            "details": self.details,
            "status": self.status,
            "created_at": self.created_at,
            "resolved_at": self.resolved_at,
            "operation_id": self.operation_id,
        }


@dataclass
class OperationLog:
    id: Optional[int] = None
    operation_id: str = ""
    operation_type: str = ""  # import_scan, update_scan, woo_import, woo_update, system
    supplier_name: Optional[str] = None
    category_url: Optional[str] = None
    items_processed: int = 0
    items_succeeded: int = 0
    items_failed: int = 0
    status: str = "in_progress"  # in_progress, completed, failed, stopped_early
    stop_reason: Optional[str] = None
    details: Optional[str] = None  # JSON string
    created_at: Optional[str] = None
    completed_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "operation_id": self.operation_id,
            "operation_type": self.operation_type,
            "supplier_name": self.supplier_name,
            "category_url": self.category_url,
            "items_processed": self.items_processed,
            "items_succeeded": self.items_succeeded,
            "items_failed": self.items_failed,
            "status": self.status,
            "stop_reason": self.stop_reason,
            "details": self.details,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
        }


@dataclass
class ScrapedCandidate:
    """Internal candidate representation passed between scraping, comparison, and import."""
    title: str
    supplier_name: str
    supplier_product_url: str
    supplier_price: Optional[float] = None
    old_price: Optional[float] = None
    availability: str = "unknown"  # in_stock, out_of_stock, unknown
    supplier_sku: Optional[str] = None
    supplier_reference: Optional[str] = None
    main_image: Optional[str] = None
    gallery_images: List[str] = field(default_factory=list)
    description: str = ""
    cleaned_description: str = ""
    short_description: str = ""
    cleaned_short_description: str = ""
    specifications: Dict[str, str] = field(default_factory=dict)
    brand: Optional[str] = None
    attributes: Dict[str, Any] = field(default_factory=dict)
    variations: List[Dict[str, Any]] = field(default_factory=list)
    pixatech_match_status: str = "new"  # new, existing, possible_duplicate, match_found
    proposed_pixatech_price: Optional[float] = None
    pricing_rule_applied: Optional[str] = None
    review_status: str = "ready"  # ready, needs_review, approved, rejected
    review_reasons: List[str] = field(default_factory=list)
    selected: bool = False
    woo_product_id: Optional[int] = None
    destination_category_id: Optional[int] = None
    destination_category_url: Optional[str] = None
    destination_category_name: Optional[str] = None
    focus_keyphrase: str = ""
    seo_title: str = ""
    meta_description: str = ""
    seo_status: str = "not_saved"  # not_saved, verified, failed
