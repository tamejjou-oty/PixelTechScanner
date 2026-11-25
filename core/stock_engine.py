"""
Stock Ordering Engine for PixelTech Scanner.
Implements the critical stock ordering rule optimization and ordering validation.
"""

from typing import List, Dict, Any, Optional, Tuple
from database.models import ScrapedCandidate, TrackedProduct
from core.logging_manager import logger


class StockOrderingEngine:
    """
    Enforces the category stock ordering rule:
    1. Products marked 'En stock' appear first.
    2. Products marked 'Rupture de stock' appear afterwards.
    
    Once the scanner positively identifies the first confirmed 'Rupture de stock',
    it can safely stop scanning subsequent products.
    """

    def __init__(self):
        # Stores category validation status in memory / config
        self._validation_cache: Dict[str, bool] = {}

    def is_ordering_rule_validated(self, supplier_name: str, category_url: str) -> bool:
        """Checks if the ordering rule has been validated for this supplier and category."""
        key = f"{supplier_name.lower()}:{category_url.strip().lower()}"
        return self._validation_cache.get(key, True)  # Default enabled per specification

    def set_ordering_rule_validated(self, supplier_name: str, category_url: str, validated: bool) -> None:
        """Sets the validation status for a supplier category."""
        key = f"{supplier_name.lower()}:{category_url.strip().lower()}"
        self._validation_cache[key] = validated
        logger.info(f"[StockOrderingEngine] Ordering rule for {key} set to {validated}")

    def should_stop_category_scan(
        self,
        current_candidate: ScrapedCandidate,
        supplier_name: str,
        category_url: str,
        stop_enabled: bool = True
    ) -> Tuple[bool, Optional[str]]:
        """
        Determines whether category scanning should stop immediately.
        
        Strict Conditions:
        - Must be positively confirmed 'out_of_stock'.
        - Never stop on 'unknown', network error, or missing stock label.
        - Must be enabled and category ordering validated.
        """
        if not stop_enabled:
            return False, None

        if not self.is_ordering_rule_validated(supplier_name, category_url):
            return False, None

        if current_candidate.availability == "out_of_stock":
            reason = f"Confirmed 'Rupture de stock' product encountered: '{current_candidate.title}'"
            return True, reason

        return False, None

    def can_apply_early_stop_to_tracked(
        self,
        tracked_products: List[TrackedProduct],
        is_category_ordered: bool = False
    ) -> bool:
        """
        Special safety rule for Update Products:
        Do NOT automatically apply early stopping to tracked products unless
        their sequence is explicitly proven to preserve the original supplier category order.
        """
        if not is_category_ordered:
            return False
        return True


stock_ordering_engine = StockOrderingEngine()
