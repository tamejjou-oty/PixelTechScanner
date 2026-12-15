"""
Yoast SEO Generator for PixelTech Scanner.
Generates relevant Focus Keyphrases (2-4 words), natural French SEO Titles,
optimized Meta Descriptions (140-155 chars), and WordPress image attachment metadata.
Applies competitor name cleaning rules while preserving product models and specifications.
"""

import re
from typing import Tuple, Dict, Any, Optional, List
from database.models import ScrapedCandidate
from core.description_cleaner import description_cleaner
from core.logging_manager import logger


class SEOGenerator:
    """Generates Yoast-compatible Focus Keyphrase, SEO Title, Meta Description, and Image Metadata."""

    def __init__(self, cleaner=None):
        self.cleaner = cleaner or description_cleaner

    def _get_product_type(self, candidate: ScrapedCandidate) -> str:
        """Determines concise product type from category or title."""
        category_name = (candidate.destination_category_name or "").strip().lower()
        title = candidate.title.strip().lower()

        if "souris" in category_name or "souris" in title:
            return "Souris Gamer" if any(k in title for k in ["gamer", "gaming"]) else "Souris"
        elif "clavier" in category_name or "clavier" in title:
            return "Clavier Gamer" if any(k in title for k in ["gamer", "gaming"]) else "Clavier"
        elif "casque" in category_name or "casque" in title or "headset" in title:
            return "Casque Gamer" if any(k in title for k in ["gamer", "gaming"]) else "Casque"
        elif "ecran" in category_name or "moniteur" in title or "écran" in category_name:
            return "Écran PC"
        elif "tapis" in category_name or "mousepad" in title:
            return "Tapis de Souris"
        elif "chaise" in category_name or "fauteuil" in title:
            return "Chaise Gamer"
        elif "micro" in category_name or "microphone" in title:
            return "Microphone"
        elif "manette" in category_name or "controller" in title:
            return "Manette"
        else:
            return candidate.destination_category_name or "Informatique"

    def _extract_short_model(self, candidate: ScrapedCandidate) -> str:
        """Extracts the primary model identifier or short model name from product title."""
        brand = (candidate.brand or "").strip()
        title = candidate.title.strip()

        # Remove leading brand if present
        remainder = title
        if brand and title.lower().startswith(brand.lower()):
            remainder = title[len(brand):].strip(" -:_")

        # Noise / marketing tokens to strip when looking for core model
        noise = {
            "1k", "2k", "4k", "8k", "rgb", "noir", "blanc", "black", "white",
            "pro", "plus", "edition", "gamer", "gaming", "ultra", "usb",
            "filaire", "wireless", "sans", "fil", "bleu", "rouge", "red", "blue"
        }

        tokens = [t for t in re.split(r"[\s\-_/]+", remainder) if t]
        if not tokens:
            return remainder

        # Check for model code pattern (e.g. M816, H260, K552, G24F, 300, M711)
        model_codes = [t for t in tokens if re.search(r"\d", t) and t.lower() not in noise]
        named_models = [t for t in tokens if t.lower() not in noise and not re.search(r"\d", t)]

        # If a recognized model code is found, combine with primary named model if short
        if model_codes:
            code = model_codes[0]
            # If preceding token is a named model (e.g. VERSA 300, COBRA M711)
            code_idx = tokens.index(code)
            if code_idx > 0 and tokens[code_idx - 1].lower() not in noise:
                return f"{tokens[code_idx - 1]} {code}"
            return code
        elif named_models:
            return " ".join(named_models[:2])
        else:
            # Fallback to first 2 tokens of remainder
            return " ".join(tokens[:2])

    def generate_focus_keyphrase(self, candidate: ScrapedCandidate) -> str:
        """
        Generates a concise, highly relevant Focus Keyphrase (typically 2 to 4 words).
        Format: [Brand] [Model] [Modifier or Type]
        Examples:
          - 'Redragon M816 Wireless' (3 words)
          - 'MSI VERSA 300 Souris' (4 words)
          - 'Redragon H260 Casque' (3 words)
        """
        brand = (candidate.brand or "").strip()
        title = candidate.title.strip()

        if brand and title.lower().startswith(brand.lower()):
            brand = title[:len(brand)]

        model = self._extract_short_model(candidate)
        prod_type = self._get_product_type(candidate)
        short_type = prod_type.split()[0]  # e.g. "Souris", "Casque", "Clavier"

        # Check for important modifier in title (e.g. Wireless / Sans fil)
        has_wireless = any(w in title.lower() for w in ["wireless", "sans fil", "sans-fil"])

        # Clean supplier names in components
        cleaned_brand, _ = self.cleaner.clean_description(brand) if brand else ("", 0)
        cleaned_model, _ = self.cleaner.clean_description(model)

        # Assemble candidate keyphrase tokens
        parts = []
        if cleaned_brand:
            parts.append(cleaned_brand)
        if cleaned_model:
            parts.append(cleaned_model)

        combined = " ".join(parts)
        num_words = len(combined.split())

        # If model has 2+ words (e.g. VERSA 300), append short product type to form 4-word phrase
        if num_words == 3 and short_type and short_type.lower() not in combined.lower():
            parts.append(short_type)
        elif has_wireless and "wireless" not in combined.lower() and num_words <= 2:
            parts.append("Wireless")
        elif short_type and short_type.lower() not in combined.lower() and num_words <= 2:
            parts.append(short_type)

        keyphrase = " ".join(parts)
        keyphrase, _ = self.cleaner.clean_description(keyphrase)
        keyphrase = re.sub(r"\s+", " ", keyphrase).strip(" -:,.")

        # Strict limit: 2 to 4 words
        words = keyphrase.split()
        if len(words) > 4:
            keyphrase = " ".join(words[:4])
        elif len(words) < 2 and short_type:
            keyphrase = f"{keyphrase} {short_type}".strip()

        logger.info(f"[SEOGenerator] Generated Focus Keyphrase ({len(keyphrase.split())} words): '{keyphrase}' for '{title}'")
        return keyphrase

    def generate_seo_title(self, candidate: ScrapedCandidate) -> str:
        """
        Generates a clean, readable SEO Title optimized for Google and Yoast (50-60 chars, max 65).
        Format: [Clean Product Title] – [Product Type] | YourBrand
        """
        title = candidate.title.strip()
        prod_type = self._get_product_type(candidate)
        short_type = prod_type.split()[0]

        # Clean any competitor references
        clean_title, _ = self.cleaner.clean_description(title)
        clean_title = re.sub(r"\s+", " ", clean_title).strip(" -:,.")

        # Check if product type is already in clean_title
        if short_type.lower() in clean_title.lower():
            seo_title = f"{clean_title} | YourBrand"
        else:
            seo_title = f"{clean_title} – {prod_type} | YourBrand"

        # If too long, drop product type suffix
        if len(seo_title) > 65:
            seo_title = f"{clean_title} | YourBrand"

        # If still too long, shorten title sensibly
        if len(seo_title) > 65:
            brand = (candidate.brand or "").strip()
            model = self._extract_short_model(candidate)
            if brand and model:
                seo_title = f"{brand} {model} – {prod_type} | YourBrand"
            if len(seo_title) > 65:
                seo_title = seo_title[:62].rstrip(" ,.-") + " | YourBrand"

        logger.info(f"[SEOGenerator] Generated SEO Title ({len(seo_title)} chars): '{seo_title}'")
        return seo_title

    def generate_meta_description(self, candidate: ScrapedCandidate) -> str:
        """
        Generates an engaging, natural French Meta Description suitable for Google SERP snippet (140-155 chars).
        Uses only verified technical characteristics without cutting off mid-sentence.
        """
        title = candidate.title.strip()
        clean_title, _ = self.cleaner.clean_description(title)
        specs = candidate.specifications or {}
        prod_type = self._get_product_type(candidate)

        # Determine appropriate French article/noun
        type_lower = prod_type.lower()
        if "souris" in type_lower:
            noun = "la souris"
        elif "casque" in type_lower:
            noun = "le casque"
        elif "clavier" in type_lower:
            noun = "le clavier"
        elif "ecran" in type_lower or "écran" in type_lower:
            noun = "l'écran PC"
        else:
            noun = "le produit"

        # Shorten title if very long so it fits neatly in 140-155 chars
        display_title = clean_title
        if len(display_title) > 35:
            brand = (candidate.brand or "").strip()
            model = self._extract_short_model(candidate)
            if brand and model:
                display_title = f"{brand} {model}"

        # Extract verified specifications with units
        highlights = []

        # DPI (Mice)
        dpi = specs.get("Résolution (DPI)") or specs.get("Résolution maximale (dpi)") or specs.get("DPI")
        if dpi:
            dpi_clean = re.sub(r"(?i)personnalisable", "", str(dpi)).strip()
            if "dpi" not in dpi_clean.lower():
                dpi_clean = f"{dpi_clean} DPI"
            highlights.append(dpi_clean)

        # Sensor
        sensor = specs.get("Type de capteur") or specs.get("Capteur")
        if sensor and "optique" in str(sensor).lower():
            highlights.append("capteur optique")

        # Audio / Headsets
        audio = specs.get("Audio") or specs.get("Son") or specs.get("Type de son")
        if audio and "7.1" in str(audio):
            highlights.append("son 7.1")
        elif "casque" in type_lower and any("micro" in k.lower() for k in specs):
            highlights.append("micro intégré")

        # Connectivity
        conn = specs.get("Connectivité") or specs.get("Connexion") or specs.get("Interface")
        if conn:
            c_str = str(conn).lower()
            if "sans fil" in c_str or "wireless" in c_str:
                highlights.append("sans fil")
            elif "filaire" in c_str or "usb" in c_str:
                highlights.append("filaire USB")

        # Buttons / Keys
        buttons = specs.get("Nombre de boutons")
        if buttons:
            highlights.append(f"{buttons} boutons")

        specs_summary = ", ".join(highlights[:2]) if highlights else ""

        # Draft description targeting 140–155 characters as complete sentences
        if specs_summary:
            base_sentence = f"Achetez {noun} {display_title} chez YourBrand au Maroc : {specs_summary}."
        else:
            base_sentence = f"Découvrez {noun} {display_title} au meilleur prix chez YourBrand au Maroc."

        # Closing sentence to achieve optimal SERP snippet length
        closing_options = [
            "Livraison rapide partout au Maroc et garantie officielle.",
            "Livraison rapide et soignée dans tout le Maroc.",
            "Profitez du meilleur prix au Maroc avec livraison express.",
            "Livraison rapide partout au Maroc."
        ]

        meta = f"{base_sentence} {closing_options[0]}"
        if len(meta) > 158:
            meta = f"{base_sentence} {closing_options[1]}"
        if len(meta) > 158:
            meta = f"{base_sentence} {closing_options[2]}"
        if len(meta) > 158:
            meta = f"{base_sentence} {closing_options[3]}"

        # Clean any remaining competitor names
        cleaned_meta, _ = self.cleaner.clean_description(meta)
        cleaned_meta = re.sub(r"\s+", " ", cleaned_meta).strip()

        # Guarantee no mid-sentence cuts and complete punctuation
        if not cleaned_meta.endswith("."):
            cleaned_meta += "."

        logger.info(f"[SEOGenerator] Generated Meta Description ({len(cleaned_meta)} chars): '{cleaned_meta}'")
        return cleaned_meta

    def generate_image_metadata(
        self,
        candidate: ScrapedCandidate,
        image_url: str,
        is_main: bool = False,
        index: int = 1
    ) -> Dict[str, str]:
        """
        Generates accessible, optimized WordPress Media Library metadata for product images.
        Populates Alt Text, Title, Caption, and Description.
        """
        brand = (candidate.brand or "").strip()
        model = self._extract_short_model(candidate)
        prod_type = self._get_product_type(candidate)

        short_name = f"{brand} {model}".strip() if (brand and model) else candidate.title[:40].strip()

        # 1. Alt Text (Accessible and unique per image view)
        if is_main or index == 1:
            alt_text = f"{prod_type} {short_name} - Vue principale"
        else:
            alt_text = f"{short_name} {prod_type} - Photo {index}"

        # 2. Image Title (clean title in media library)
        image_title = f"{short_name} - Photo {index}"

        # 3. Image Caption (clean and informative)
        caption = f"{short_name} disponible chez YourBrand" if short_name else ""

        # 4. Image Description (factual product description)
        description = f"Photo officielle du produit {candidate.title} au Maroc chez YourBrand."

        # Clean all supplier references
        alt_text, _ = self.cleaner.clean_description(alt_text)
        image_title, _ = self.cleaner.clean_description(image_title)
        caption, _ = self.cleaner.clean_description(caption)
        description, _ = self.cleaner.clean_description(description)

        return {
            "src": image_url,
            "name": image_title[:100],
            "alt": alt_text[:120],
            "caption": caption[:100],
            "description": description[:200]
        }

    def enrich_candidate_seo(self, candidate: ScrapedCandidate) -> ScrapedCandidate:
        """Enriches the candidate with Focus Keyphrase, SEO Title, and Meta Description."""
        if not candidate.focus_keyphrase:
            candidate.focus_keyphrase = self.generate_focus_keyphrase(candidate)
        if not candidate.seo_title:
            candidate.seo_title = self.generate_seo_title(candidate)
        if not candidate.meta_description:
            candidate.meta_description = self.generate_meta_description(candidate)
        return candidate


seo_generator = SEOGenerator()
