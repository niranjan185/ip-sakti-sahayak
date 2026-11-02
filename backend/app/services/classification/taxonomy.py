"""Product and formulation classification taxonomy service for Phase 2.

Provides schema validation, loading, inspection, and serialization
of the initial 5 Ayurveda product categories grounded in the legal corpus.
"""

import json
from pathlib import Path
from typing import List, Optional

from backend.app.core.config import get_settings
from backend.app.schemas.product_classification import (
    EvidenceStatus,
    ProductCategory,
    ProductTaxonomy,
)


class ProductTaxonomyService:
    """Service for loading and inspecting the product classification taxonomy."""

    def __init__(self, taxonomy_file: Optional[Path] = None):
        """Initialize the taxonomy service with an optional custom file path."""
        settings = get_settings()
        default_path = settings.BASE_DIR / "data" / "taxonomy" / "product_taxonomy.json"
        self.taxonomy_path = taxonomy_file or default_path
        self._taxonomy: Optional[ProductTaxonomy] = None

    def load_taxonomy(self) -> ProductTaxonomy:
        """Load and validate the product classification taxonomy.

        Returns:
            Validated ProductTaxonomy Pydantic model.

        Raises:
            FileNotFoundError: If the taxonomy file does not exist.
            ValueError: If the taxonomy file fails schema validation.
        """
        if not self.taxonomy_path.exists():
            raise FileNotFoundError(f"Taxonomy file not found at: {self.taxonomy_path}")

        try:
            with open(self.taxonomy_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._taxonomy = ProductTaxonomy.model_validate(data)
            return self._taxonomy
        except json.JSONDecodeError as e:
            raise ValueError(f"Malformed JSON in taxonomy file: {e}") from e
        except Exception as e:
            raise ValueError(f"Failed to validate taxonomy schema: {e}") from e

    def get_taxonomy(self) -> ProductTaxonomy:
        """Retrieve the cached taxonomy or load it if not yet loaded."""
        if self._taxonomy is None:
            return self.load_taxonomy()
        return self._taxonomy

    def list_categories(self) -> List[ProductCategory]:
        """Return all product categories in the taxonomy."""
        return self.get_taxonomy().categories

    def get_category(self, category_id: str) -> Optional[ProductCategory]:
        """Retrieve a specific category by its stable identifier.

        Args:
            category_id: The unique category machine identifier.

        Returns:
            ProductCategory if found, None otherwise.
        """
        normalized_id = category_id.lower().strip()
        for cat in self.list_categories():
            if cat.category_id.lower().strip() == normalized_id:
                return cat
        return None

    def get_categories_by_status(self, status: EvidenceStatus) -> List[ProductCategory]:
        """Filter categories by their corpus evidence status."""
        return [cat for cat in self.list_categories() if cat.evidence_status == status]


_taxonomy_service_instance: Optional[ProductTaxonomyService] = None


def get_product_taxonomy_service() -> ProductTaxonomyService:
    """Singleton getter for the ProductTaxonomyService."""
    global _taxonomy_service_instance
    if _taxonomy_service_instance is None:
        _taxonomy_service_instance = ProductTaxonomyService()
    return _taxonomy_service_instance
