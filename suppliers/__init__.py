"""
Supplier module registry for PixelTech Scanner.
"""

from typing import Optional, Dict
from suppliers.base_supplier import BaseSupplier
from suppliers.zonetech.zonetech_supplier import ZoneTechSupplier
from suppliers.ultrapc.ultrapc_supplier import UltraPCSupplier


def get_supplier(name: str, **kwargs) -> Optional[BaseSupplier]:
    """Factory function to instantiate supplier adapters by name."""
    clean_name = name.strip().lower().replace(" ", "").replace("-", "")
    if clean_name in ["zonetech", "zonetech.ma"]:
        return ZoneTechSupplier(**kwargs)
    elif clean_name in ["ultrapc", "ultrapc.ma"]:
        return UltraPCSupplier(**kwargs)
    return None
