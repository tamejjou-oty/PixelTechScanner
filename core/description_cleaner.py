"""
Description Cleaning Engine for PixelTech Scanner.
Safely replaces supplier and competitor references (e.g. SupplierA, SupplierB) with YourBrand
while strictly preserving product names, brand names, model numbers, technical standards, and HTML.
"""

import re
from typing import Tuple, List, Dict, Any
from core.logging_manager import logger

# Suppliers to replace
DEFAULT_SUPPLIERS = ["SupplierA", "Supplier A", "suppliera", "SupplierB", "Supplier B", "supplierb"]
TARGET_COMPANY = "YourBrand"


def strip_unwanted_css(html_content: str) -> str:
    """
    Strips unwanted CSS style blocks, Qt rich text headers/boilerplates,
    and malformed style tags from product description and short description HTML.
    
    Specifically eliminates:
    <style type="text/css">
    p, li { white-space: pre-wrap; }
    hr { height: 1px; border-width: 0; }
    li.unchecked::marker { content: "\\2610"; }
    li.checked::marker { content: "\\2612"; }
    </style>
    as well as variants with <br /> tags inserted by WordPress wpautop.
    
    Guarantees:
    - Never leaves <style> blocks in product descriptions or short descriptions.
    - Strips Qt wrappers (<!DOCTYPE>, <html>, <head>, <meta qrichtext>, <body>).
    - Preserves all legitimate product HTML, text, tables, lists, images, and inline formatting.
    """
    if not html_content or not isinstance(html_content, str):
        return ""

    text = html_content

    # 1. Strip all <style ...>...</style> blocks (including multiline, case-insensitive, with any inner <br> or <br />)
    text = re.sub(r"<style\b[^>]*>.*?</style\s*>", "", text, flags=re.DOTALL | re.IGNORECASE)

    # 2. Strip any orphaned or malformed style tags
    text = re.sub(r"</?style\b[^>]*>", "", text, flags=re.IGNORECASE)

    # 3. Strip Qt / HTML document wrappers
    text = re.sub(r"<!DOCTYPE[^>]*>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<head\b[^>]*>.*?</head\s*>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"</?head[^>]*>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"</?html[^>]*>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<meta\b[^>]*>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<body\b[^>]*>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"</body\s*>", "", text, flags=re.IGNORECASE)

    # 4. Strip stray <br /> or <br> that might have been adjacent to the removed style block at the start
    text = text.strip()
    while text.startswith("<br>") or text.startswith("<br/>") or text.startswith("<br />"):
        text = re.sub(r"^(?:<br\s*/?>)+", "", text, flags=re.IGNORECASE).strip()

    return text


class DescriptionCleaner:
    """Performs safe, word-boundary, case-insensitive supplier name replacements."""

    def __init__(self, target_company: str = TARGET_COMPANY, suppliers_to_replace: List[str] = None):
        self.target_company = target_company
        self.suppliers_to_replace = suppliers_to_replace or DEFAULT_SUPPLIERS

    def clean_description(self, raw_html: str) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Cleans the input description by replacing supplier identity references with YourBrand.
        Also strips any unwanted CSS blocks or Qt document wrappers.
        
        Rules:
        - Word-boundary matching: \b(SupplierA|Supplier A|SupplierB|Supplier B)\b
        - Avoid replacing inside technical keywords or unrelated substrings.
        - Preserves HTML markup intact.
        - Replaces supplier domains (e.g. suppliera.example -> yourstore.example).
        - Strips unwanted CSS style blocks.
        - Returns (cleaned_html, list_of_replacements).
        """
        if not raw_html or not isinstance(raw_html, str):
            return "", []

        # Strip any unwanted style blocks or Qt wrappers first
        cleaned = strip_unwanted_css(raw_html)
        replacements_log = []

        # First handle domain references: suppliera.example -> yourstore.example
        domain_patterns = [
            (r"https?://(?:www\.)?suppliera\.example/?", "https://yourstore.example/"),
            (r"https?://(?:www\.)?supplierb\.example/?", "https://yourstore.example/"),
            (r"\bsuppliera\.example\b", "yourstore.example"),
            (r"\bsuppliera\.example\b", "yourstore.example"),
            (r"\bsupplierb\.example\b", "yourstore.example"),
            (r"\bsupplierb\.example\b", "yourstore.example"),
        ]

        for pat, repl in domain_patterns:
            matches = list(re.finditer(pat, cleaned, flags=re.IGNORECASE))
            if matches:
                cleaned, count = re.subn(pat, repl, cleaned, flags=re.IGNORECASE)
                for m in matches:
                    replacements_log.append({
                        "original": m.group(0),
                        "replacement": repl,
                        "type": "domain_replacement"
                    })

        # Next, replace brand/company mentions with word boundaries
        # Avoid changing when preceded or followed by specific hardware terms if any
        for sup in self.suppliers_to_replace:
            # Escape regex special chars
            escaped = re.escape(sup)
            # Word boundary regex
            pattern = rf"\b{escaped}\b"
            matches = list(re.finditer(pattern, cleaned, flags=re.IGNORECASE))
            if matches:
                cleaned, count = re.subn(pattern, self.target_company, cleaned, flags=re.IGNORECASE)
                for m in matches:
                    replacements_log.append({
                        "original": m.group(0),
                        "replacement": self.target_company,
                        "type": "supplier_name_replacement"
                    })

        # Standardize heading hierarchy: convert <h1> to <h2> so description doesn't create multiple H1 tags
        cleaned = re.sub(r"<\s*h1\b([^>]*)>(.*?)<\s*/\s*h1\s*>", r"<h2\1>\2</h2>", cleaned, flags=re.DOTALL | re.IGNORECASE)

        # Remove redundant external contact phrases if present (e.g. "contactez SupplierA")
        if replacements_log:
            logger.info(f"[DescriptionCleaner] Made {len(replacements_log)} replacements in product description.")

        return cleaned, replacements_log

    @staticmethod
    def highlight_changes(original: str, cleaned: str) -> str:
        """Produces a side-by-side or marked-up diff text for UI preview."""
        if original == cleaned:
            return "No supplier references found. Description is clean."
        return f"Changes detected: {len(original)} chars -> {len(cleaned)} chars."


description_cleaner = DescriptionCleaner()
