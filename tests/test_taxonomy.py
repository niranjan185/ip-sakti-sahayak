"""Tests for Task 2.1 — Product Classification Taxonomy.

Verifies:
- Representation of all 5 initial product categories
- Stable, unique category IDs
- Required schema fields and validation
- Accurate evidence status (supported vs partially supported)
- Honest tracking of unverified or absent legal references
- Schema roundtrip serialization and non-legal-advice disclaimer presence
"""

import json
import unittest
from pathlib import Path

from backend.app.schemas.product_classification import (
    EvidenceStatus,
    ProductCategory,
    ProductTaxonomy,
)
from backend.app.services.classification.taxonomy import (
    ProductTaxonomyService,
    get_product_taxonomy_service,
)


class TestProductTaxonomy(unittest.TestCase):
    """Unit tests for the Phase 2 product classification taxonomy."""

    def setUp(self):
        """Set up taxonomy service pointing to the project taxonomy JSON."""
        self.service = get_product_taxonomy_service()
        self.taxonomy = self.service.get_taxonomy()

    def test_all_five_initial_categories_represented(self):
        """Verify that all five initial product categories are present in the taxonomy."""
        expected_ids = {
            "classical_generic_asu",
            "patent_proprietary_asu",
            "phytopharmaceutical",
            "ayurveda_aahar",
            "asu_cosmetic",
        }
        actual_ids = {cat.category_id for cat in self.taxonomy.categories}
        self.assertTrue(
            expected_ids.issubset(actual_ids),
            f"Missing required categories. Expected at least {expected_ids}, got {actual_ids}"
        )
        self.assertEqual(len(self.taxonomy.categories), 5)

    def test_category_ids_are_unique_and_stable(self):
        """Verify that all category IDs are unique, lowercase, and non-empty."""
        ids = [cat.category_id for cat in self.taxonomy.categories]
        self.assertEqual(len(ids), len(set(ids)), "Category IDs must be strictly unique")
        for cat_id in ids:
            self.assertTrue(cat_id.islower(), f"Category ID '{cat_id}' must be lowercase")
            self.assertNotIn(" ", cat_id, f"Category ID '{cat_id}' must not contain whitespace")

    def test_required_schema_fields_present_and_valid(self):
        """Verify that every category satisfies the Pydantic schema requirements."""
        for cat in self.taxonomy.categories:
            self.assertIsInstance(cat.category_id, str)
            self.assertGreater(len(cat.category_id), 0)

            self.assertIsInstance(cat.display_name, str)
            self.assertGreater(len(cat.display_name), 0)

            self.assertIsInstance(cat.short_description, str)
            self.assertGreater(len(cat.short_description), 10)

            # Regulatory context checks
            reg = cat.regulatory_context
            self.assertGreater(len(reg.governing_act), 0)
            self.assertGreater(len(reg.licensing_authority), 0)
            self.assertGreater(len(reg.statutory_provisions), 0)
            self.assertGreater(len(reg.ipr_considerations), 0)

            # Evidence status and notes
            self.assertIn(cat.evidence_status, EvidenceStatus)
            self.assertGreater(len(cat.classification_notes), 10)
            self.assertIsInstance(cat.known_limitations, list)

    def test_evidence_status_categorization(self):
        """Verify that categories are accurately classified as supported or partially supported."""
        supported_ids = {
            cat.category_id
            for cat in self.service.get_categories_by_status(EvidenceStatus.SUPPORTED)
        }
        partially_supported_ids = {
            cat.category_id
            for cat in self.service.get_categories_by_status(EvidenceStatus.PARTIALLY_SUPPORTED)
        }

        # Categories with primary statutory text in corpus
        self.assertIn("classical_generic_asu", supported_ids)
        self.assertIn("patent_proprietary_asu", supported_ids)
        self.assertIn("phytopharmaceutical", supported_ids)

        # Categories with missing primary gazettes or partial coverage
        self.assertIn("ayurveda_aahar", partially_supported_ids)
        self.assertIn("asu_cosmetic", partially_supported_ids)

    def test_honest_tracking_of_unverified_and_absent_references(self):
        """Verify that absent/unverified legal instruments are explicitly flagged as is_verified_in_corpus=False."""
        # 1. Ayurveda Aahara must flag missing FSSAI 2022 primary gazette
        aahar_cat = self.service.get_category("ayurveda_aahar")
        self.assertIsNotNone(aahar_cat)
        unverified_aahar_refs = [
            ref for ref in aahar_cat.corpus_references if not ref.is_verified_in_corpus
        ]
        self.assertGreater(
            len(unverified_aahar_refs), 0,
            "Ayurveda Aahara must explicitly record unverified/absent primary FSSAI gazette"
        )
        self.assertIn("Food Safety and Standards (Ayurveda Aahara) Regulations", unverified_aahar_refs[0].document_title)

        # 2. ASU Cosmetic must flag absent Cosmetics Rules, 2020
        cosmetic_cat = self.service.get_category("asu_cosmetic")
        self.assertIsNotNone(cosmetic_cat)
        unverified_cosmetic_refs = [
            ref for ref in cosmetic_cat.corpus_references if not ref.is_verified_in_corpus
        ]
        self.assertGreater(
            len(unverified_cosmetic_refs), 0,
            "ASU Cosmetic must explicitly record absent modern Cosmetics Rules 2020"
        )

        # 3. Phytopharmaceutical must flag absent clinical trial protocols under New Drugs Rules
        phyto_cat = self.service.get_category("phytopharmaceutical")
        self.assertIsNotNone(phyto_cat)
        unverified_phyto_refs = [
            ref for ref in phyto_cat.corpus_references if not ref.is_verified_in_corpus
        ]
        self.assertGreater(
            len(unverified_phyto_refs), 0,
            "Phytopharmaceuticals must explicitly record absent 2019 New Drugs clinical trial protocols"
        )

    def test_non_legal_advice_disclaimer_present(self):
        """Verify that the taxonomy carries a non-legal-advice disclaimer."""
        self.assertIn("informational", self.taxonomy.disclaimer.lower())
        self.assertIn("legal advice", self.taxonomy.disclaimer.lower())

    def test_taxonomy_serialization_roundtrip(self):
        """Verify that the taxonomy model serializes to JSON and roundtrips without data loss."""
        json_str = self.taxonomy.model_dump_json()
        data = json.loads(json_str)
        reloaded = ProductTaxonomy.model_validate(data)

        self.assertEqual(len(reloaded.categories), len(self.taxonomy.categories))
        for orig, reconstituted in zip(self.taxonomy.categories, reloaded.categories):
            self.assertEqual(orig.category_id, reconstituted.category_id)
            self.assertEqual(orig.display_name, reconstituted.display_name)
            self.assertEqual(orig.evidence_status, reconstituted.evidence_status)
            self.assertEqual(len(orig.corpus_references), len(reconstituted.corpus_references))


if __name__ == "__main__":
    unittest.main()
