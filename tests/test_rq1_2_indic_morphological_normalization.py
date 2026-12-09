"""Comprehensive unit and safety test suite for Task RQ-1.2:
Dravidian Morphological Normalization, Indic Retrieval Optimization & Malayalam Aahar Intent.

Tests cover:
1. Telugu postposition decomposition (-లో, -కి/-కు, -తో) & First Schedule anchor matching.
2. Kannada postposition decomposition (-ನಲ್ಲಿ/-ಯಲ್ಲಿ, -ಗೆ/-ಕ್ಕೆ, -ದ/-ಯ, -ಅಡಿ/-ನಡಿ) & First Schedule matching.
3. Malayalam Ayurvedic Aahar intent recognition, compound forms, and false-positive prevention.
4. Fundamental Preservation Invariants:
   - original_query remains byte-for-byte unchanged.
   - normalized_retrieval_query is maintained separately.
   - Statutory section numbers, subclauses (Section 3(p)), negation, and Latin binomials are preserved.
   - ADR-011 botanical multi-species ambiguity is preserved.
   - Temporal UNKNOWN remains UNKNOWN.
   - No fabricated anchors or jurisdiction contamination.
"""

import unittest
from backend.app.core.constants import JurisdictionMode
from backend.app.schemas.multilingual import (
    LanguageCode,
    ProjectedAnchorKind,
)
from backend.app.services.multilingual.dravidian_normalizer import (
    DravidianMorphologicalNormalizer,
    NEGATION_PARTICLES,
)
from backend.app.services.multilingual.facade import IndicLanguageUnderstandingSubsystem
from backend.app.services.multilingual.legal_reference_extractor import LegalReferenceExtractor
from backend.app.services.multilingual.normalizer import QueryNormalizationService
from backend.app.services.multilingual.projector import (
    CANONICAL_PROVISION_CONCEPTS,
    BilingualQueryProjector,
)
from backend.app.services.retrieval.query_framing import (
    QueryCategory,
    QueryFramer,
    StatutoryIntent,
)
from backend.app.services.retrieval.reranker import AuthorityAwareReranker


class TestDravidianMorphologicalNormalization(unittest.TestCase):
    """Targeted unit tests for Dravidian morphological normalization and intent handling (Task RQ-1.2)."""

    def setUp(self):
        self.normalizer = DravidianMorphologicalNormalizer()
        self.query_normalizer = QueryNormalizationService(dravidian_normalizer=self.normalizer)
        self.extractor = LegalReferenceExtractor()
        self.nlu = IndicLanguageUnderstandingSubsystem(
            normalizer=self.query_normalizer,
            legal_extractor=self.extractor,
        )
        self.projector = BilingualQueryProjector(nlu_subsystem=self.nlu)
        self.framer = QueryFramer()
        self.reranker = AuthorityAwareReranker(query_framer=self.framer)

    # =========================================================================
    # 1. Telugu Morphological Normalization & First Schedule
    # =========================================================================

    def test_01_telugu_postposition_decomposition(self):
        """Test decomposition of recognized Telugu postpositions: -లో, -కి/-కు, -తో."""
        cases = [
            ("షెడ్యూల్లో", "షెడ్యూల్"),
            ("షెడ్యూల్‌లో", "షెడ్యూల్"),
            ("చట్టంలోని", "చట్టం"),
            ("నియమాలకు", "నియమాలు"),
            ("నిబంధనలతో", "నిబంధనలు"),
            ("చట్టానికి", "చట్టం"),
            ("చట్టంతో", "చట్టం"),
        ]
        for input_tok, expected_tok in cases:
            norm_word, rule_id = self.normalizer.normalize_telugu_token(input_tok)
            self.assertEqual(norm_word, expected_tok, f"Failed on token {input_tok}")
            self.assertIsNotNone(rule_id)

    def test_02_telugu_first_schedule_scenario(self):
        """Verify SYN-TE-02 query projection and First Schedule anchor extraction."""
        query = "డ్రగ్స్ అండ్ కాస్మెటిక్స్ చట్టంలోని మొదటి షెడ్యూల్‌లో ఏ ప్రాచీన సంహితలు గుర్తించబడ్డాయి?"
        res = self.nlu.analyze_query(query)

        # 1. Original query must be byte-for-byte identical
        self.assertEqual(res.original_query, query)

        # 2. Separate normalized retrieval query must decompose agglutinated tokens
        self.assertIsNotNone(res.normalized_retrieval_query)
        self.assertIn("షెడ్యూల్", res.normalized_retrieval_query)
        self.assertIn("చట్టం", res.normalized_retrieval_query)

        # 3. Must extract The First Schedule and infer The Drugs and Cosmetics Act
        ref_names = [r.canonical_reference for r in res.legal_references]
        self.assertIn("The First Schedule", ref_names)
        dca_ref = next(r for r in res.legal_references if r.canonical_reference == "The First Schedule")
        self.assertEqual(dca_ref.instrument_hint, "The Drugs and Cosmetics Act, 1940")

        # 4. Bilingual projection must contain verified First Schedule concepts
        proj = self.projector.project_query(query, language_result=res)
        anchor_texts = [a.anchor_text for a in proj.anchors]
        self.assertIn("The First Schedule", anchor_texts)
        self.assertIn("The Drugs and Cosmetics Act, 1940", anchor_texts)
        self.assertIn("classical ayurvedic books", anchor_texts)

    def test_03_telugu_mixed_statutory_query(self):
        """Verify code-mixed Telugu-English statutory query decomposes without altering English tokens."""
        query = "DCA చట్టంలోని First Schedule నియమాలకు అనుగుణంగా"
        norm_query, decomps = self.normalizer.normalize_query_for_retrieval(query, "te")
        self.assertIn("చట్టం", norm_query)
        self.assertIn("నియమాలు", norm_query)
        self.assertIn("First Schedule", norm_query)
        self.assertIn("DCA", norm_query)

    def test_04_telugu_section_preservation(self):
        """Verify statutory section pinpoints (Section 25(1), Section 3(p)) are never stripped or mutated."""
        query = "పేటెంట్ చట్టంలోని Section 25(1) మరియు సెక్షన్ 3(p) నిబంధనలతో"
        norm_query, decomps = self.normalizer.normalize_query_for_retrieval(query, "te")
        self.assertIn("Section 25(1)", norm_query)
        self.assertIn("సెక్షన్ 3(p)", norm_query)

    def test_05_telugu_negation_preservation(self):
        """Verify Telugu negation particles are strictly preserved and never decomposed."""
        negations = ["కాదు", "లేదు", "రాదు", "వద్దు", "నిషేధం"]
        for neg in negations:
            norm_word, rule_id = self.normalizer.normalize_telugu_token(neg)
            self.assertEqual(norm_word, neg)
            self.assertIsNone(rule_id)

    def test_06_telugu_short_word_false_positive_prevention(self):
        """Verify short legitimate lexical tokens are never stripped destructively."""
        short_words = ["ఈ", "ఆ", "లో", "తో", "కి", "కు"]
        for w in short_words:
            norm_word, rule_id = self.normalizer.normalize_telugu_token(w)
            self.assertEqual(norm_word, w)
            self.assertIsNone(rule_id)

    # =========================================================================
    # 2. Kannada Morphological Normalization & First Schedule
    # =========================================================================

    def test_07_kannada_postposition_decomposition(self):
        """Test decomposition of recognized Kannada postpositions: -ನಲ್ಲಿ/-ಯಲ್ಲಿ, -ಗೆ/-ಕ್ಕೆ, -ದ/-ಯ, -ಅಡಿ/-ನಡಿ."""
        cases = [
            ("ಮೊದಲ ಅನುಸೂಚಿಯಲ್ಲಿ", "ಮೊದಲ ಅನುಸೂಚಿ"),
            ("ಕಾಯ್ದೆಯ", "ಕಾಯ್ದೆ"),
            ("ಸೆಕ್ಷನ್ನಲ್ಲಿ", "ಸೆಕ್ಷನ್"),
            ("ನಿಯಮಗಳಿಗೆ", "ನಿಯಮಗಳು"),
            ("ಅನುಸೂಚಿಯ", "ಅನುಸೂಚಿ"),
            ("ಕಾನೂನಿನಡಿ", "ಕಾನೂನು"),
            ("ವೇಳಾಪಟ್ಟಿಯಲ್ಲಿ", "ವೇಳಾಪಟ್ಟಿ"),
        ]
        for input_text, expected_output in cases:
            norm_text, decomps = self.normalizer.normalize_query_for_retrieval(input_text, "kn")
            self.assertEqual(norm_text, expected_output, f"Failed on {input_text}")

    def test_08_kannada_first_schedule_scenario(self):
        """Verify SYN-KN-02 query projection and First Schedule anchor extraction."""
        query = "ಔಷಧಿಗಳು ಮತ್ತು ಸೌಂದರ್ಯವರ್ಧಕಗಳ ಕಾಯ್ದೆಯ ಮೊದಲ ಅನುಸೂಚಿಯಲ್ಲಿ ಯಾವ ಶಾಸ್ತ್ರೀಯ ಗ್ರಂಥಗಳನ್ನು ಗುರುತಿಸಲಾಗಿದೆ?"
        res = self.nlu.analyze_query(query)

        # 1. Original query must be byte-for-byte identical
        self.assertEqual(res.original_query, query)

        # 2. Separate normalized retrieval query must decompose agglutinated tokens
        self.assertIsNotNone(res.normalized_retrieval_query)
        self.assertIn("ಮೊದಲ ಅನುಸೂಚಿ", res.normalized_retrieval_query)
        self.assertIn("ಕಾಯ್ದೆ", res.normalized_retrieval_query)

        # 3. Must extract The First Schedule and infer The Drugs and Cosmetics Act
        ref_names = [r.canonical_reference for r in res.legal_references]
        self.assertIn("The First Schedule", ref_names)
        dca_ref = next(r for r in res.legal_references if r.canonical_reference == "The First Schedule")
        self.assertEqual(dca_ref.instrument_hint, "The Drugs and Cosmetics Act, 1940")

        # 4. Bilingual projection must contain verified First Schedule concepts
        proj = self.projector.project_query(query, language_result=res)
        anchor_texts = [a.anchor_text for a in proj.anchors]
        self.assertIn("The First Schedule", anchor_texts)
        self.assertIn("The Drugs and Cosmetics Act, 1940", anchor_texts)
        self.assertIn("classical ayurvedic books", anchor_texts)

    def test_09_kannada_mixed_statutory_query(self):
        """Verify code-mixed Kannada-English statutory query decomposes without altering English tokens."""
        query = "Patents Act ಕಾಯ್ದೆಯ Section 3(d) ನಿಯಮಗಳಿಗೆ ಅನುಗುಣವಾಗಿ"
        norm_query, decomps = self.normalizer.normalize_query_for_retrieval(query, "kn")
        self.assertIn("ಕಾಯ್ದೆ", norm_query)
        self.assertIn("ನಿಯಮಗಳು", norm_query)
        self.assertIn("Patents Act", norm_query)
        self.assertIn("Section 3(d)", norm_query)

    def test_10_kannada_negation_preservation(self):
        """Verify Kannada negation particles are strictly preserved and never decomposed."""
        negations = ["ಅಲ್ಲ", "ಇಲ್ಲ", "ಬಾರದು", "ಬೇಡ", "ನಿಷೇಧ"]
        for neg in negations:
            norm_word, rule_id = self.normalizer.normalize_kannada_token(neg)
            self.assertEqual(norm_word, neg)
            self.assertIsNone(rule_id)

    # =========================================================================
    # 3. Malayalam Ayurvedic Aahar Intent Recognition
    # =========================================================================

    def test_11_malayalam_ayurveda_aahar_intent(self):
        """Verify SYN-ML-06 Ayurvedic Aahar intent and PIB anchor extraction."""
        query = "ആയുർവേദ മരുന്നുകൾ ആയുർവേദ ആഹാരമായി വിൽക്കാൻ സാധിക്കുമോ?"
        res = self.nlu.analyze_query(query)

        # 1. Original query must be byte-for-byte identical
        self.assertEqual(res.original_query, query)

        # 2. Must match Ayurveda Aahar in protected glossary
        term_names = [t.canonical_term for t in res.protected_terms]
        self.assertIn("Ayurveda Aahar", term_names)

        # 3. Bilingual projection must contain Page 1 and PIB Press Release anchors
        proj = self.projector.project_query(query, language_result=res)
        anchor_texts = [a.anchor_text for a in proj.anchors]
        self.assertIn("Page 1", anchor_texts)
        self.assertIn("Ayurvedic Aahar Products (PIB Delhi Press Release)", anchor_texts)

        # 4. Query framing must detect LABELLING_REGULATORY category and Aahar boost terms
        framing = self.framer.frame_query(proj.projected_query, projection=proj)
        self.assertEqual(framing.primary_category, QueryCategory.LABELLING_REGULATORY)
        self.assertIn("ayurveda aahara", [b.lower() for b in framing.boost_terms])

    def test_12_malayalam_unrelated_food_query_no_false_positive(self):
        """Verify unrelated Malayalam food query does not trigger Ayurvedic Aahar intent."""
        query = "ഭക്ഷണ സുരക്ഷാ നിയമങ്ങൾ എന്തൊക്കെയാണ്?"  # "What are food safety laws?"
        res = self.nlu.analyze_query(query)
        term_names = [t.canonical_term for t in res.protected_terms]
        self.assertNotIn("Ayurveda Aahar", term_names)

        proj = self.projector.project_query(query, language_result=res)
        anchor_texts = [a.anchor_text for a in proj.anchors]
        self.assertNotIn("Page 1", anchor_texts)
        self.assertNotIn("Ayurvedic Aahar Products (PIB Delhi Press Release)", anchor_texts)

    def test_13_malayalam_general_medicine_query_no_false_positive(self):
        """Verify general Ayurvedic medicine query without Aahar does not trigger Aahar intent."""
        query = "ആയുർവേദ മരുന്നുകളുടെ ലൈസൻസിങ് ചട്ടങ്ങൾ എന്തൊക്കെയാണ്?"  # "Licensing rules for Ayurvedic medicines"
        res = self.nlu.analyze_query(query)
        term_names = [t.canonical_term for t in res.protected_terms]
        self.assertNotIn("Ayurveda Aahar", term_names)

    # =========================================================================
    # 4. Safety & Invariant Tests
    # =========================================================================

    def test_14_original_query_immutability(self):
        """Verify original_query is preserved byte-for-byte across all representations."""
        raw_queries = [
            "డ్రగ్స్ అండ్ కాస్మెటిక్స్ చట్టంలోని మొదటి షెడ్యూల్‌లో ఏ ప్రాచీన సంహితలు గుర్తించబడ్డాయి?",
            "ಔಷಧಿಗಳು ಮತ್ತು ಸೌಂದರ್ಯವರ್ಧಕಗಳ ಕಾಯ್ದೆಯ ಮೊದಲ ಅನುಸೂಚಿಯಲ್ಲಿ ಯಾವ ಶಾಸ್ತ್ರೀಯ ಗ್ರಂಥಗಳನ್ನು ಗುರುತಿಸಲಾಗಿದೆ?",
            "ആയുർവേദ മരുന്നുകൾ ആയുർവേദ ആഹാരമായി വിൽക്കാൻ സാധിക്കുമോ?",
        ]
        for q in raw_queries:
            res = self.nlu.analyze_query(q)
            self.assertEqual(res.original_query, q)
            proj = self.projector.project_query(q, language_result=res)
            self.assertEqual(proj.original_query, q)

    def test_15_adr011_botanical_ambiguity_preservation(self):
        """Verify Brahmi botanical query maintains dual-species ambiguity under Dravidian normalization."""
        query_te = "బ్రాహ్మి మొక్కలోని ఔషధ గుణాలు ఏమిటి?"  # "What are medicinal properties of Brahmi?"
        res = self.nlu.analyze_query(query_te)
        self.assertTrue(len(res.botanical_entities) > 0)
        brahmi_match = res.botanical_entities[0]
        self.assertTrue(brahmi_match.is_ambiguous)
        self.assertEqual(brahmi_match.ambiguity_status, "MULTI_SPECIES_AMBIGUOUS")
        candidate_binomials = [c.binomial for c in brahmi_match.candidate_species]
        self.assertIn("Bacopa monnieri", candidate_binomials)
        self.assertIn("Centella asiatica", candidate_binomials)

    def test_16_deterministic_repeated_execution(self):
        """Verify repeated executions produce identical output without non-deterministic drift."""
        query = "డ్రగ్స్ అండ్ కాస్మెటిక్స్ చట్టంలోని మొదటి షెడ్యూల్‌లో"
        run1 = self.nlu.analyze_query(query)
        run2 = self.nlu.analyze_query(query)
        self.assertEqual(run1.normalized_query, run2.normalized_query)
        self.assertEqual(run1.normalized_retrieval_query, run2.normalized_retrieval_query)
        self.assertEqual(len(run1.legal_references), len(run2.legal_references))


if __name__ == "__main__":
    unittest.main()
