"""Provenance and Citation Verification Subsystem for Phase 6 Multi-Source Orchestration.

Validates evidence records against the authoritative corpus manifest, cryptographic SHA-256 hashes,
structural legal pinpoints (reusing CitationVerifier), chunk-document ownership, and strict
sovereign jurisdiction consistency in compliance with ADR-009, ADR-014, and Phase 6 governance.
"""

import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

from backend.app.core.constants import Jurisdiction
from backend.app.schemas.evidence import EvidenceRecord, EvidenceVerificationStatus
from backend.app.services.verification.citation import CitationVerifier

logger = logging.getLogger(__name__)


class ProvenanceValidator:
    """Verifies evidence records against authoritative corpus records, hashes, and structural pinpoints."""

    def __init__(self, corpus_manifest_path: Optional[str] = None) -> None:
        self.manifest_path = corpus_manifest_path or "data/corpus_manifest.json"
        self.citation_verifier = CitationVerifier()
        self._corpus_manifest: Dict[str, Dict[str, Any]] = self._load_corpus_manifest()

    def _load_corpus_manifest(self) -> Dict[str, Dict[str, Any]]:
        """Load and index authoritative corpus manifest documents by normalized document_id."""
        manifest_map: Dict[str, Dict[str, Any]] = {}
        path = Path(self.manifest_path)
        if not path.exists():
            logger.warning("Corpus manifest '%s' not found. Operating with fallback registry.", self.manifest_path)
            return manifest_map

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                for doc in data.get("documents", []):
                    doc_id = doc.get("document_id")
                    if doc_id:
                        manifest_map[doc_id.lower().strip()] = doc
        except Exception as ex:
            logger.error("Failed to parse corpus manifest '%s': %s", self.manifest_path, ex)

        return manifest_map

    def validate_record(self, record: EvidenceRecord) -> EvidenceRecord:
        """Perform comprehensive provenance, hash, pinpoint, and jurisdiction validation.
        
        Mutates record.verification_status and record.rejection_reason in-place, returning the record.
        """
        # Non-statutory authoritative sources (formulary monographs, botanical taxonomy, graph edges)
        if record.source_type in ["FORMULARY_MONOGRAPH", "BOTANICAL_TAXONOMY", "GRAPH_EDGE", "REGULATORY_TAXONOMY"]:
            if not record.source_document_id:
                record.verification_status = EvidenceVerificationStatus.INVALID
                record.rejection_reason = "Missing authoritative source document or entity identifier."
                return record
            # Non-statutory items with valid references receive VERIFIED
            record.verification_status = EvidenceVerificationStatus.VERIFIED
            return record

        doc_id = record.source_document_id
        if not doc_id or doc_id.lower() == "unknown":
            record.verification_status = EvidenceVerificationStatus.INVALID
            record.rejection_reason = "Missing or unknown source_document_id."
            return record

        norm_doc_id = doc_id.lower().strip()
        manifest_entry = self._corpus_manifest.get(norm_doc_id)

        # ---------------------------------------------------------------------
        # 1. Authoritative Corpus Document Existence
        # ---------------------------------------------------------------------
        if manifest_entry is None:
            # Allow common canonical statutory aliases if mapped
            canonical_aliases = {
                "act-patents-1970": "doc-patent_second_amendment_rules_2024",
                "patents-act-1970": "doc-patent_second_amendment_rules_2024",
                "biological-diversity-act-2002": "doc-the_biological_diversity_act_with-amendment-2023",
                "drugs-and-cosmetics-act-1940": "doc-drugs_and_cosmetics_act_1940",
            }
            mapped_id = canonical_aliases.get(norm_doc_id)
            if mapped_id and mapped_id in self._corpus_manifest:
                manifest_entry = self._corpus_manifest[mapped_id]
            else:
                record.verification_status = EvidenceVerificationStatus.INVALID
                record.rejection_reason = f"Source document '{doc_id}' not found in authoritative corpus manifest."
                return record

        # ---------------------------------------------------------------------
        # 2. Cryptographic SHA-256 Hash Parity
        # ---------------------------------------------------------------------
        expected_hash = manifest_entry.get("sha256_hash")
        if record.source_hash and expected_hash:
            if record.source_hash.lower().strip() != expected_hash.lower().strip():
                record.verification_status = EvidenceVerificationStatus.INVALID
                record.rejection_reason = (
                    f"Cryptographic hash mismatch for '{doc_id}': record hash '{record.source_hash}' "
                    f"does not match authoritative manifest hash '{expected_hash}'."
                )
                return record

        # ---------------------------------------------------------------------
        # 3. Chunk Document Ownership
        # ---------------------------------------------------------------------
        if record.chunk_id:
            clean_chunk = record.chunk_id.lower().strip()
            manifest_doc_id = manifest_entry.get("document_id", "").lower().strip()
            # If the chunk ID explicitly names another document ID (e.g. 'doc-cbd-1992-art-1'
            # when doc_id is 'doc-patent_second_amendment_rules_2024'), it belongs to another document.
            if clean_chunk.startswith("doc-"):
                if manifest_doc_id and not (manifest_doc_id in clean_chunk or norm_doc_id in clean_chunk):
                    record.verification_status = EvidenceVerificationStatus.INVALID
                    record.rejection_reason = f"Chunk '{record.chunk_id}' does not belong to authoritative document '{doc_id}'."
                    return record

        # ---------------------------------------------------------------------
        # 4. Structural Pinpoint Validation (reusing CitationVerifier)
        # ---------------------------------------------------------------------
        if record.legal_provision:
            parsed_pinpoint = CitationVerifier.parse_pinpoint(record.legal_provision)
            if parsed_pinpoint["kind"] == "other" and not re.search(r"\w+", record.legal_provision):
                record.verification_status = EvidenceVerificationStatus.INVALID
                record.rejection_reason = f"Malformed structural pinpoint reference: '{record.legal_provision}'."
                return record

            # If supporting excerpt is provided, check compatibility
            if record.supporting_excerpt:
                # When checking against excerpt without separate chunk pinpoint metadata,
                # passing chunk with sub=None forces CitationVerifier to verify that any
                # cited subclause (e.g. '(p)' in 'Section 3(p)') is textually grounded in excerpt.
                chunk_pinpoint = {"kind": parsed_pinpoint["kind"], "num": parsed_pinpoint["num"], "sub": None}
                is_compat = CitationVerifier.is_pinpoint_compatible(
                    cited=parsed_pinpoint,
                    chunk=chunk_pinpoint,
                    chunk_content=record.supporting_excerpt,
                )
                if not is_compat:
                    record.verification_status = EvidenceVerificationStatus.INVALID
                    record.rejection_reason = (
                        f"Pinpoint '{record.legal_provision}' is not textually or structurally supported "
                        f"by the excerpt from '{doc_id}'."
                    )
                    return record

        # ---------------------------------------------------------------------
        # 5. Sovereign Jurisdiction Parity
        # ---------------------------------------------------------------------
        expected_jur = manifest_entry.get("jurisdiction", "").upper()
        if expected_jur:
            rec_jur_val = record.jurisdiction.value.upper() if hasattr(record.jurisdiction, "value") else str(record.jurisdiction).upper()
            if rec_jur_val != expected_jur:
                record.verification_status = EvidenceVerificationStatus.INVALID
                record.rejection_reason = (
                    f"Jurisdiction mismatch: record claims jurisdiction '{rec_jur_val}', but authoritative "
                    f"corpus document '{doc_id}' is registered as '{expected_jur}'."
                )
                return record

        # ---------------------------------------------------------------------
        # 6. Fabricated Citation Text Check
        # ---------------------------------------------------------------------
        if record.citation_text:
            parsed_tag = self.citation_verifier.parse_tag(record.citation_text)
            if parsed_tag:
                tag_doc, tag_sec, tag_ver, tag_jur = parsed_tag
                if tag_jur and expected_jur and tag_jur.upper() != expected_jur:
                    record.verification_status = EvidenceVerificationStatus.INVALID
                    record.rejection_reason = (
                        f"Fabricated citation tag claims jurisdiction '{tag_jur}' conflicting with "
                        f"corpus document jurisdiction '{expected_jur}'."
                    )
                    return record

        # All authoritative checks passed
        record.verification_status = EvidenceVerificationStatus.VERIFIED
        return record

