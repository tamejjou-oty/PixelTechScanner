"""
Supplier module registry for PixelTech Scanner.
"""

from typing import Optional, Dict
from suppliers.base_supplier import BaseSupplier
from suppliers.suppliera.suppliera_supplier import SupplierASupplier
from suppliers.supplierb.supplierb_supplier import SupplierBSupplier


def get_supplier(name: str, **kwargs) -> Optional[BaseSupplier]:
    """Factory function to instantiate supplier adapters by name."""
    clean_name = name.strip().lower().replace(" ", "").replace("-", "")
    if clean_name in ["suppliera", "suppliera.example"]:
        return SupplierASupplier(**kwargs)
    elif clean_name in ["supplierb", "supplierb.example"]:
        return SupplierBSupplier(**kwargs)
    return None
