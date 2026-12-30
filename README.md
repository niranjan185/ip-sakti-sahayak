# IP-SAKTI Sahayak

**A Multilingual Retrieval-Augmented AI Assistant for Intellectual Property, Traditional Knowledge, Access and Benefit Sharing, and Regulatory Guidance for Ayurveda**

---

> [!IMPORTANT]
> **DISCLAIMER: INFORMATIONAL GUIDANCE ONLY — NOT LEGAL ADVICE**
> IP-SAKTI Sahayak is an academic research project developed to provide verifiable, source-grounded informational guidance. The system **does not provide legal advice** and is not a substitute for qualified legal practitioners, patent attorneys, regulatory consultants, or authorized statutory bodies. The underlying Large Language Model (LLM) is **not** a legal authority. All substantive assertions must be verified against primary authoritative statutory gazettes, acts, rules, and regulations.

---

## Explore the implementation

Start with the [FastAPI entry point](backend/app/main.py) and [API endpoints](backend/app/api/v1/endpoints). The endpoint modules separate query handling, retrieval, classification and prior-art research. The [frontend](frontend) contains the browser interface.

For evaluation, compare the [classical retrieval script](run_classical_eval.py) and [hybrid evaluation script](run_hybrid_eval.py). See [tests](tests) for individual checks. The roadmap below describes project plans separately from these code paths.

## 1. Overview & Problem Statement

Ayurveda integrates codified classical knowledge and community-held biological resources. Innovators, researchers, AYUSH startups, MSMEs, cultivators, and students often struggle to navigate the complex, overlapping regulatory and intellectual property frameworks governing Ayurvedic products:

- **Intellectual Property Rights (IPR):** Patents (and specific non-patentability exclusions such as Section 3(p) for traditional knowledge), Trademarks, Geographical Indications, Copyright, and Plant Varieties.
- **Traditional Knowledge & Biodiversity:** Access and Benefit Sharing (ABS) requirements under the Biological Diversity Act, 2002/2023, National Biodiversity Authority (NBA) approvals, and TKDL prior art.
- **Regulatory Approvals:** Drugs & Cosmetics Act & Rules (Classical ASU vs. Patent/Proprietary formulations vs. Phytopharmaceuticals), FSSAI *Ayurveda Aahar* food safety standards, and cosmetic regulations.
- **Jurisdictional Divergence:** Distinct statutory mandates between Indian domestic law and international regimes (TRIPS, Nagoya Protocol, CBD, WIPO, PCT, foreign botanical directives).

**IP-SAKTI Sahayak** addresses this fragmentation by delivering a source-grounded, verifiable conversational assistant that retrieves exclusively from curated legal documents, enforces citation transparency down to the exact section/rule, explicitly segregates jurisdictions, and safely abstains when evidence is insufficient.

---

## 2. Conceptual MVP Architecture

The system operates on an inspectable linear RAG pipeline designed to guarantee provenance and prevent hallucination:

```
User Query
   ↓
Query Processing & Entity Framing
   ↓
Document Retrieval (Curated Indian Legal Corpus)
   ↓
Relevant Chunks & Structural Metadata
   ↓
Relevance Filtering & Thresholding
   ↓
Context Construction (Constrained Grounding Prompt)
   ↓
LLM Generation
   ↓
Citation Verification (Cross-referenced against Context IDs)
   ↓
Safety & Confidence Check (High / Medium / Low / Abstain)
   ↓
Final Output with Traceable Citations & Statutory Disclaimer
```

---

## 3. Documentation Map

To maintain strict architectural discipline, the project is organized into foundational documents:

- 📄 [PROJECT.md](file:///d:/projects/ip-sakti-sahayak/PROJECT.md): Full project specification, background, user personas, formulation hierarchy, legal scopes, and multi-phase roadmap.
- 🏛️ [ARCHITECTURE.md](file:///d:/projects/ip-sakti-sahayak/ARCHITECTURE.md): System architecture, linear RAG pipeline, 11-field document metadata schema, citation verification protocol, confidence calculation, and abstention rules.
- 📋 [DECISIONS.md](file:///d:/projects/ip-sakti-sahayak/DECISIONS.md): Architectural Decision Records (ADRs 001–005) documenting accepted architectural choices and open technical decisions.
- 📌 [TODO.md](file:///d:/projects/ip-sakti-sahayak/TODO.md): Phased task tracking from Phase 0 (Foundation) through Phase 8 (Production hardening).
- 📜 [CHANGELOG.md](file:///d:/projects/ip-sakti-sahayak/CHANGELOG.md): Semantic version log tracking project iterations and milestones.

---

## 4. Development Principles & Non-Negotiable Rules

1. **Grounded Retrieval:** The system retrieves strictly from authoritative, version-tracked legal and regulatory corpora.
2. **Zero Hallucination Tolerance:** The system will never fabricate an Act, Section, Rule, Regulation, Treaty, Article, or URL.
3. **Safe Abstention:** If the curated corpus lacks sufficient evidence, the assistant will explicitly state its inability to answer rather than synthesize unverified claims.
4. **Jurisdictional Segregation:** Indian domestic law and international regimes are strictly separated and never conflated.
5. **Simplicity First:** Build incrementally: $\text{Simple} \rightarrow \text{Working} \rightarrow \text{Tested} \rightarrow \text{Documented} \rightarrow \text{Improved}$. Complex agentic architectures are avoided in early phases.

---

## 5. Phased Roadmap Summary

- **Phase 0:** Project Foundation & Documentation *(Completed)*
- **Phase 1:** Citation-Grounded RAG MVP (India Focus) *(Completed)*
- **Phase 2:** Product & Formulation Classification Engine *(Completed)*
- **Phase 3:** India vs. International Jurisdiction Routing
- **Phase 4:** ABS, Traditional Knowledge & Prior-Art Assistance
- **Phase 5:** Legal Knowledge Graph Integration
- **Phase 6:** Agentic Multi-Source Orchestration
- **Phase 7:** Multilingual Support & Bhashini Voice Capabilities
- **Phase 8:** Deployment, Security Hardening & Empirical Evaluation
