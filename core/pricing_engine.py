"""
Category Pricing Engine for PixelTech Scanner.
Calculates proposed Pixatech prices based on most-specific category pricing rules.
Supports Fixed MAD Margin and Percentage Margin.
"""

from typing import Optional, Tuple, Dict, Any, List
from database.models import CategoryPricingRule, ScrapedCandidate
from database.database_manager import db_manager
from core.logging_manager import logger


class PricingEngine:
    """Calculates approved sale prices and records rule provenance."""

    def __init__(self, database_manager=None):
        self.db = database_manager or db_manager

    def calculate_price(
        self,
        supplier_price: Optional[float],
        supplier_name: str,
        supplier_category_url: Optional[str] = None,
        pixatech_category_url: Optional[str] = None,
        custom_rule: Optional[CategoryPricingRule] = None
    ) -> Tuple[Optional[float], Optional[str], Optional[CategoryPricingRule]]:
        """
        Calculates proposed Pixatech price for a given supplier price.
        
        Returns:
            Tuple of (proposed_price, rule_description, matched_rule)
            If no rule applies or supplier_price is invalid, returns (None, reason, None).
        """
        if supplier_price is None or supplier_price <= 0:
            return None, "Invalid supplier price (missing or <= 0)", None

        rule = custom_rule or self.db.find_matching_rule(
            supplier_name=supplier_name,
            supplier_category_url=supplier_category_url,
            pixatech_category_url=pixatech_category_url
        )

        if not rule:
            logger.warning(
                f"[PricingEngine] No applicable pricing rule found for supplier='{supplier_name}', "
                f"supplier_cat='{supplier_category_url}', pixa_cat='{pixatech_category_url}'. Marking as Needs Review."
            )
            return None, "Missing applicable category pricing rule", None

        # Pricing Mode A: Fixed MAD Margin
        # Formula: Pixatech Price = Supplier Price + Fixed Margin
        if rule.pricing_mode == "fixed":
            proposed = supplier_price + float(rule.margin_value)
            desc = f"Fixed Margin (+{rule.margin_value:.2f} MAD) via Rule #{rule.id}"

        # Pricing Mode B: Percentage Margin
        # Formula: Pixatech Price = Supplier Price * (1 + Percentage / 100)
        elif rule.pricing_mode == "percentage":
            multiplier = 1.0 + (float(rule.margin_value) / 100.0)
            proposed = supplier_price * multiplier
            desc = f"Percentage Margin (+{rule.margin_value:.1f}%) via Rule #{rule.id}"

        else:
            return None, f"Unknown pricing mode: {rule.pricing_mode}", None

        # Round to 2 decimal places
        proposed_rounded = round(proposed, 2)
        return proposed_rounded, desc, rule

    def apply_pricing_to_candidate(
        self,
        candidate: ScrapedCandidate,
        supplier_category_url: Optional[str] = None,
        pixatech_category_url: Optional[str] = None
    ) -> ScrapedCandidate:
        """Applies pricing rule directly to candidate object."""
        proposed, desc, rule = self.calculate_price(
            supplier_price=candidate.supplier_price,
            supplier_name=candidate.supplier_name,
            supplier_category_url=supplier_category_url,
            pixatech_category_url=pixatech_category_url
        )
        if proposed is not None:
            candidate.proposed_pixatech_price = proposed
            candidate.pricing_rule_applied = desc
        else:
            candidate.proposed_pixatech_price = None
            candidate.pricing_rule_applied = None
            candidate.review_status = "needs_review"
            candidate.review_reasons.append(desc or "Pricing rule calculation failed")
        return candidate


# Singleton
pricing_engine = PricingEngine()
