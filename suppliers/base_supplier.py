"""
Base supplier interface and abstract adapter.
Defines required methods for category scanning, detail extraction, stock ordering optimization,
and live verification.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Tuple, Callable
import time
import requests
from bs4 import BeautifulSoup

from database.models import ScrapedCandidate
from core.logging_manager import logger


class BaseSupplier(ABC):
    """Abstract base class that all supplier adapters must inherit from."""

    def __init__(self, name: str, base_url: str, request_delay: float = 1.0, timeout: int = 25):
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.request_delay = request_delay
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
        })

    @abstractmethod
    def scan_category(
        self,
        category_url: str,
        max_pages: int = 50,
        stop_on_rupture: bool = True,
        progress_callback: Optional[Callable[[int, int, str], None]] = None
    ) -> Tuple[List[ScrapedCandidate], Dict[str, Any]]:
        """
        Scans a supplier category page across pagination.
        
        Returns:
            Tuple of:
            - List of ScrapedCandidate objects discovered.
            - Scan metadata dictionary:
                {
                    "supplier": self.name,
                    "category_url": category_url,
                    "total_pages_scanned": int,
                    "products_processed": int,
                    "verified_in_stock": int,
                    "first_confirmed_out_of_stock": Optional[str],
                    "stop_reason": str,
                    "ordering_validated": bool
                }
        """
        pass

    @abstractmethod
    def extract_product_details(self, candidate: ScrapedCandidate) -> ScrapedCandidate:
        """
        Visits the individual supplier product page to extract full specifications,
        images, reference, SKU, brand, and description.
        """
        pass

    @abstractmethod
    def verify_price_and_stock(self, product_url: str) -> Tuple[Optional[float], str, int]:
        """
        Quickly verifies current price and availability for an existing tracked product.
        
        Returns:
            Tuple of (current_price, availability_status, http_status_code)
            availability_status is strictly: 'in_stock', 'out_of_stock', or 'unknown'.
        """
        pass

    @abstractmethod
    def validate_category_ordering(self, category_url: str) -> bool:
        """
        Validates whether the category follows the En Stock first, Rupture second ordering rule.
        """
        pass

    def clean_price(self, price_str: Optional[str]) -> Optional[float]:
        """Utility method to safely extract a floating point MAD price from text."""
        if not price_str:
            return None
        import re
        # Handle cases like "239,00 MAD", "2 390,00 MAD", "2.390,00MAD"
        # If text contains both old and sale price, extract the last amount (typically sale price)
        # e.g. "399,00MAD... 239,00MAD" -> 239.0
        amounts = re.findall(r'(\d+[\s\.]?\d*[\,\.]\d{2})', price_str)
        if not amounts:
            # Try integer format
            amounts = re.findall(r'(\d+[\s\.]?\d*)', price_str)
        if amounts:
            target = amounts[-1]
            # Replace spaces and thousand separators
            target = target.replace(" ", "").replace("\xa0", "")
            if "," in target and "." in target:
                target = target.replace(".", "").replace(",", ".")
            elif "," in target:
                target = target.replace(",", ".")
            try:
                val = float(target)
                return round(val, 2)
            except ValueError:
                return None
        return None
