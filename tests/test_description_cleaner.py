"""
Unit tests for DescriptionCleaner.
Verifies supplier name replacements (SupplierA, SupplierB -> YourBrand),
word boundary safety, brand/model preservation, and HTML preservation.
"""

import pytest
from core.description_cleaner import DescriptionCleaner


def test_suppliera_replacement():
    cleaner = DescriptionCleaner(target_company="YourBrand")
    text = "<p>Achetez votre souris chez SupplierA au meilleur prix au Maroc.</p>"
    cleaned, reps = cleaner.clean_description(text)
    assert "chez YourBrand au meilleur prix" in cleaned
    assert len(reps) == 1
    assert reps[0]["original"] == "SupplierA"
    assert reps[0]["replacement"] == "YourBrand"


def test_supplierb_replacement():
    cleaner = DescriptionCleaner(target_company="YourBrand")
    text = "<p>Disponible dès maintenant sur SupplierB avec livraison rapide.</p>"
    cleaned, reps = cleaner.clean_description(text)
    assert "sur YourBrand avec livraison rapide" in cleaned
    assert len(reps) == 1


def test_case_insensitive_and_variations():
    cleaner = DescriptionCleaner(target_company="YourBrand")
    text = "<p>Commandez sur suppliera ou Supplier A ou supplierb.</p>"
    cleaned, reps = cleaner.clean_description(text)
    assert "Commandez sur YourBrand ou YourBrand ou YourBrand." in cleaned
    assert len(reps) == 3


def test_domain_replacement():
    cleaner = DescriptionCleaner(target_company="YourBrand")
    text = '<p>Visitez <a href="https://suppliera.example/souris">suppliera.example</a> pour plus d\'informations.</p>'
    cleaned, reps = cleaner.clean_description(text)
    assert "https://yourstore.example" in cleaned
    assert "yourstore.example" in cleaned.lower()


def test_preserves_brands_and_model_numbers():
    cleaner = DescriptionCleaner(target_company="YourBrand")
    text = "<div>Souris MSI VERSA 300 Wireless, capteur PixArt PAW3104DB, 8000 DPI, switches Kailh 30M clics.</div>"
    cleaned, reps = cleaner.clean_description(text)
    # None of MSI, VERSA 300, PixArt, PAW3104DB, Kailh should be altered
    assert "MSI VERSA 300 Wireless" in cleaned
    assert "PixArt PAW3104DB" in cleaned
    assert "switches Kailh" in cleaned
    assert len(reps) == 0


def test_preserves_html_tags():
    cleaner = DescriptionCleaner(target_company="YourBrand")
    html = '<div class="product-desc"><h3 style="color:blue;">SupplierA Offre Spéciale</h3><ul><li>Garantie 12 Mois</li></ul></div>'
    cleaned, reps = cleaner.clean_description(html)
    assert '<h3 style="color:blue;">YourBrand Offre Spéciale</h3>' in cleaned
    assert "<ul><li>Garantie 12 Mois</li></ul>" in cleaned
