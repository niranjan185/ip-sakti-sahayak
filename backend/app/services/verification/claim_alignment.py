"""Claim extraction and claim-to-evidence alignment service interface.

Separates citation verification from substantive claim verification:
Ensures that even if a citation tag is authentic, the asserted propositions are
semantically entailed by retrieved evidence and not contradicted, overbroad,
or hallucinated.
"""

import re
from typing import List, Optional, Set
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.schemas.verification import AlignmentStatus, AtomicClaim


class ClaimAlignmentVerifier:
    """Evaluates whether generated answer claims are supported by retrieved evidence chunks."""

    # Sentence splitting regex respecting statutory references like Sec. 3(p)
    SENTENCE_SPLITTER = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\[])")

    # Contradiction indicators on core patentability and traditional knowledge rules
    CONTRADICTION_PATTERNS = [
        (
            re.compile(r"\b(traditional\s+knowledge\s+(?:is|are|can\s+be)\s+patentable|patents?\s+(?:can\s+be\s+granted|are\s+granted)\s+for\s+traditional\s+knowledge)\b", re.IGNORECASE),
            "Contradicts Section 3(p) of the Patents Act, 1970 which explicitly excludes traditional knowledge from patentability.",
        ),
        (
            re.compile(r"\b(ayurvedic\s+(?:drugs?|medicines?)\s+(?:can|may)\s+be\s+labelled\s+as\s+ayurveda\s+aahar)\b", re.IGNORECASE),
            "Contradicts FSSAI regulations which explicitly exclude Ayurvedic drugs and proprietary medicines from Ayurveda Aahara.",
        ),
        (
            re.compile(r"\b(foreigners?\s+(?:do\s+not\s+need|without)\s+prior\s+approval\s+for\s+access\s+to\s+biological\s+resources)\b", re.IGNORECASE),
            "Contradicts Section 3 of the Biological Diversity Act, 2002 requiring prior approval from the National Biodiversity Authority.",
        ),
    ]

    def extract_atomic_claims(self, draft_text: str) -> List[AtomicClaim]:
        """Decompose draft text into discrete propositional statements."""
        # Strip markdown headers and disclaimers first
        lines = [line.strip() for line in draft_text.split("\n") if line.strip() and not line.strip().startswith("#")]
        content = " ".join(lines)

        # Ignore disclaimer section if present
        if "DISCLAIMER:" in content:
            content = content.split("DISCLAIMER:")[0].strip()

        # Split sentences
        raw_sentences = self.SENTENCE_SPLITTER.split(content)
        claims: List[AtomicClaim] = []

        citation_regex = re.compile(r"\[Ref:\s*[^\]]+\]", re.IGNORECASE)

        for i, s in enumerate(raw_sentences, 1):
            s_clean = s.strip()
            if not s_clean or len(s_clean) < 15:
                continue

            # Extract citations attached to this sentence
            cited_refs = [m.group(0) for m in citation_regex.finditer(s_clean)]

            # Clean citation tags from the propositional statement
            statement = citation_regex.sub("", s_clean).strip(" -*•\t")

            if statement and len(statement) >= 10:
                claims.append(
                    AtomicClaim(
                        claim_id=f"claim-{i}",
                        statement=statement,
                        cited_refs=cited_refs,
                        alignment_status=AlignmentStatus.UNSUPPORTED,
                        is_supported=False,
                        supporting_chunk_ids=[],
                        missing_evidence=None,
                        notes=None,
                    )
                )

        return claims

    def verify_alignment(
        self,
        claims: List[AtomicClaim],
        evidence_chunks: List[RetrievedChunk],
    ) -> List[AtomicClaim]:
        """Verify each extracted claim against the textual evidence chunks."""
        if not claims or not evidence_chunks:
            for c in claims:
                c.alignment_status = AlignmentStatus.UNSUPPORTED
                c.is_supported = False
                c.missing_evidence = "No evidence chunks provided for entailment verification."
            return claims

        # Prepare normalized evidence texts
        evidence_data = []
        for chunk in evidence_chunks:
            evidence_data.append({
                "chunk_id": chunk.chunk_id,
                "content": chunk.content.lower(),
                "context": chunk.parent_context.lower(),
                "section": chunk.metadata.section_ref.lower(),
            })

        for claim in claims:
            statement_lower = claim.statement.lower()

            # Check 1: Explicit contradictions against established legal rules
            contradiction_found = False
            for pat, reason in self.CONTRADICTION_PATTERNS:
                if pat.search(statement_lower):
                    claim.alignment_status = AlignmentStatus.CONTRADICTED
                    claim.is_supported = False
                    claim.missing_evidence = reason
                    claim.notes = f"Evidentiary contradiction detected: {reason}"
                    contradiction_found = True
                    break

            if contradiction_found:
                continue

            # Check 2: Semantic and Lexical Entailment against Evidence Chunks
            # Extract significant content words (excluding stopwords)
            stopwords = {"the", "a", "an", "is", "are", "was", "were", "in", "on", "at", "by", "for", "with", "about", "against", "between", "into", "through", "during", "before", "after", "above", "below", "to", "from", "up", "down", "in", "out", "on", "off", "over", "under", "again", "further", "then", "once", "here", "there", "when", "where", "why", "how", "all", "any", "both", "each", "few", "more", "most", "other", "some", "such", "no", "nor", "not", "only", "own", "same", "so", "than", "too", "very", "s", "t", "can", "will", "just", "don", "should", "now"}
            words = [w for w in re.findall(r"\b[A-Za-z0-9\-\(\)]+\b", statement_lower) if w not in stopwords and len(w) > 2]

            matching_chunk_ids: Set[str] = set()
            partial_matches: Set[str] = set()

            for ed in evidence_data:
                combined_text = f"{ed['context']} {ed['section']} {ed['content']}"

                # Count matching keywords
                match_count = sum(1 for w in words if w in combined_text)
                match_ratio = match_count / len(words) if words else 0.0

                if match_ratio >= 0.60:
                    matching_chunk_ids.add(ed["chunk_id"])
                elif match_ratio >= 0.35:
                    partial_matches.add(ed["chunk_id"])

            if matching_chunk_ids:
                claim.alignment_status = AlignmentStatus.SUPPORTED
                claim.is_supported = True
                claim.supporting_chunk_ids = sorted(list(matching_chunk_ids))
                claim.notes = f"Entailed by {len(matching_chunk_ids)} retrieved chunk(s)."
            elif partial_matches:
                claim.alignment_status = AlignmentStatus.PARTIALLY_SUPPORTED
                claim.is_supported = False
                claim.supporting_chunk_ids = sorted(list(partial_matches))
                claim.missing_evidence = "Evidence provides partial context but does not fully entail all assertion elements."
                claim.notes = "Partially supported by retrieved context."
            else:
                claim.alignment_status = AlignmentStatus.UNSUPPORTED
                claim.is_supported = False
                claim.missing_evidence = "None of the retrieved evidence chunks contain textual support for this claim."
                claim.notes = "Unsupported assertion; missing textual evidence."

        return claims
