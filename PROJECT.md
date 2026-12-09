# IP-SAKTI Sahayak

**A Multilingual Retrieval-Augmented AI Assistant for Intellectual Property, Traditional Knowledge, Access and Benefit Sharing, and Regulatory Guidance for Ayurveda**

---

## 1. Project Background

Ayurveda embodies an extensive body of codified (e.g., classical Samhitas) and community-held traditional knowledge, utilizing diverse biological resources such as medicinal plants, microorganisms, and animal-derived substances. 

Researchers, practitioners, AYUSH startups, MSMEs, cultivators, academic scholars, and innovators operating in this space face a heavily fragmented and overlapping regulatory, intellectual property, and biodiversity framework:

- **Intellectual Property Rights (IPR):** Patents, Geographical Indications (GI), Trademarks, Copyright, Industrial Designs, Trade Secrets, and Plant Variety Protection (PPV&FR).
- **Traditional Knowledge & Biodiversity:** Traditional Knowledge Digital Library (TKDL) considerations, Section 3(p) patent exclusions under the Indian Patents Act, Biological Diversity Act compliance, and Access and Benefit Sharing (ABS) mechanisms administered by the National Biodiversity Authority (NBA) and State Biodiversity Boards (SBBs).
- **Sectoral Regulations & Standards:** Drugs and Cosmetics Act & Rules (Ayurvedic classical vs. patent/proprietary formulations, Phytopharmaceuticals), Food Safety and Standards Authority of India (FSSAI) regulations for *Ayurveda Aahar*, cosmetic regulations, labeling and advertising restrictions (e.g., Drugs and Magic Remedies Act).
- **International Frameworks & Export Markets:** TRIPS agreement, Convention on Biological Diversity (CBD), Nagoya Protocol, WIPO frameworks, PCT, Madrid System, Hague System, Budapest Treaty, and distinct foreign regulatory pathways for botanical products.

Because regulatory and IPR mandates heavily diverge based on the precise nature and classification of an Ayurvedic product, navigating these requirements is daunting. Innovators frequently lack clarity on whether their formulation is classical or proprietary, what statutory biodiversity permissions are prerequisite to patent filings, and what disclosures are legally mandated.

---

## 2. Project Objective

**IP-SAKTI Sahayak** is designed as a source-grounded, verifiable AI assistant to empower stakeholders with authoritative legal, intellectual property, traditional knowledge, ABS, and regulatory guidance tailored to Ayurveda.

The assistant is engineered to:
1. **Answer Ayurveda-specific IPR and regulatory inquiries** with exact statutory and regulatory grounding.
2. **Retrieve information strictly from curated authoritative knowledge corpora** (statutes, gazettes, rules, guidelines, treaties).
3. **Generate responses grounded in retrieved context**, using retrieval grounding, claim/evidence verification, citation verification, and safe abstention to minimize unsupported legal claims.
4. **Provide traceable, verifiable citations** down to Act, Section, Rule, Regulation, Treaty, or Gazette notification.
5. **Strictly isolate jurisdictions**, preventing conflation between Indian domestic law and international regimes.
6. **Support formulation classification** (classical, patent/proprietary, phytopharmaceutical, Ayurveda Aahar, cosmetic) as a planned capability to contextualize advice (scheduled for Phase 2).
7. **Identify potentially relevant IPR regimes and statutory provisions** (such as patentability provisions under Sections 3(e) and 3(p) of the Patents Act) as subject-matter areas within the corpus.
8. **Surface Access and Benefit Sharing (ABS) and Traditional Knowledge issues** prior to commercialization or patent filing.
9. **Enforce safe abstention**, declining to answer or requesting clarification when authoritative evidence is missing, conflicting, or inconclusive.
10. **Scale toward multilingual accessibility** across Indian languages to serve grassroots innovators and practitioners.
11. **Display prominent disclaimers** emphasizing informational guidance and the non-legal-advice status of the system.

---

## 3. Core Principles & Non-Negotiable Invariants

1. **Informational Guidance Only (Not Legal Advice):**
   The system does not replace a qualified advocate, patent attorney, regulatory consultant, or governmental authority. Every output is informational and must carry clear disclaimers.
2. **The LLM is Not the Legal Authority:**
   The foundational authority resides solely in curated, verified source documents. The LLM acts strictly as a retrieval synthesizer and linguistic interface.
3. **Strict Minimization of Unsupported Legal Claims:**
   The system enforces strict anti-fabrication constraints. Retrieval grounding, claim-to-evidence alignment, and citation parity checks are employed to prevent the fabrication of acts, sections, rules, notifications, treaty articles, case law, URLs, or registry numbers.
4. **Safe Abstention Over Guesswork:**
   If the curated knowledge base does not contain sufficient reliable evidence to answer a query, the system must explicitly abstain and state its evidentiary limitations rather than synthesizing plausible but unsupported conjectures.
5. **Jurisdictional Segregation:**
   Indian statutory frameworks and international treaties/export-market rules must remain strictly partitioned.

---

## 4. Formulation Classification Hierarchy

A product's legal and regulatory pathway depends on its formulation classification. The system will categorize queries into:

- **Classical / Generic Ayurvedic Medicine:** Formulations prepared strictly according to authoritative books listed in the First Schedule of the Drugs and Cosmetics Act, 1940.
- **Patent or Proprietary Medicine (ASU):** Formulations containing ingredients mentioned in the classical texts but formulated in innovative dosages or non-classical combinations without being purely classical.
- **New / Non-Classical ASU Drug:** Substantially modified extracts or novel therapeutic indications.
- **Phytopharmaceutical Drug:** Standardized purified fractions with defined chemical markers requiring rigorous safety and clinical evaluation under specific provisions of the Drugs Rules.
- **Ayurveda Aahar (Food / Nutraceutical):** Food prepared in accordance with recipes or processes detailed in authoritative Ayurvedic texts, regulated under the FSSAI (Ayurveda Aahar) Regulations.
- **Cosmetics:** Products intended for external cleansing, beautification, or alteration of appearance conforming to ASU cosmetic norms.

> [!NOTE]
> **Implementation Phasing Note:**
> The formulation classification hierarchy above represents a core planned capability. The interactive classification workflow and diagnostic questioning engine belong strictly to **Phase 2** and **must not be implemented during the Phase 1 MVP**. During Phase 1, the system will operate on direct user queries and optional user-provided category context.

---

## 5. Jurisdictional Scope

The system strictly bifurcates domain knowledge into:

### A. India (Domestic)
Statutory provisions and regulatory areas identified within the Indian domestic corpus include:
- The Patents Act, 1970 and Patent Rules (including key statutory subject-matter areas such as Sections 3(b), 3(c), 3(d), 3(e), 3(h), 3(i), 3(j), and 3(p); descriptions in specifications; and biological material disclosure requirements).
- The Biological Diversity Act, 2002, Biological Diversity (Amendment) Act, 2023, and ABS Regulations (National Biodiversity Authority and State Biodiversity Board approvals).
- The Drugs and Cosmetics Act, 1940 and Drugs and Cosmetics Rules, 1945 (Chapter IV-A: Ayurvedic, Siddha, and Unani drugs, Section 33EEA, Rule 158B, First Schedule classical literature).
- The Food Safety and Standards Act, 2006 & FSSAI (Ayurveda Aahar) Regulations, 2022.
- Trade Marks Act, 1999; Geographical Indications of Goods Act, 1999; Copyright Act, 1957.
- Protection of Plant Varieties and Farmers' Rights (PPV&FR) Act, 2001.
- TKDL prior-art documentation resources and Indian Patent Office Guidelines for Examination of Patent Applications relating to Traditional Knowledge and Biological Material.
- Official gazette notifications, AYUSH ministry advisories, and relevant judicial precedents.

*(Note: The corpus texts themselves constitute the primary legal authority; statutory sections listed above are scope identifiers and not pre-judged legal conclusions.)*

### B. International Frameworks
- Trade-Related Aspects of Intellectual Property Rights (TRIPS Agreement).
- Convention on Biological Diversity (CBD) and Nagoya Protocol on Access and Benefit Sharing.
- World Intellectual Property Organization (WIPO) Intergovernmental Committee (IGC) on IP and Genetic Resources, Traditional Knowledge and Folklore.
- Patent Cooperation Treaty (PCT) and Budapest Treaty on Microorganism Deposit.
- International Trademark & Design Systems (Madrid System, Hague System).
- Foreign regulatory pathways for herbal products (e.g., US FDA botanical drug guidance, EMA herbal medicinal products directives).

---

## 6. Phased Development Roadmap

- **Phase 0:** Project Foundation & Documentation *(Completed)*
- **Phase 1:** Citation-Grounded RAG MVP (India-focused curated corpus, RAG backend/pipeline, citation verification, preliminary claim/evidence verification, safe abstention, basic backend/API layer, and minimal web chat interface) *(Completed)*
- **Phase 2:** Product / Formulation Classification Module (Diagnostic decision engine) *(Completed)*
- **Phase 3:** India vs. International Jurisdiction Routing *(Completed)*
- **Phase 4:** ABS, Traditional Knowledge, and Prior-Art Assistance *(Completed — Tasks 4.1, 4.2, 4.3, 4.4, 4.5 & 4.6 completed: Source Verification, Botanical Governance, ABS Decision Engine, Classical Retrieval, Prior-Art Evidentiary Matcher, Web UI Integration, and Master 90-case Evaluation completed with CONDITIONAL PASS; see ADR-011, TASK_4_2_REMEDIATION_REPORT.md, TASK_4_3_IMPLEMENTATION_REPORT.md, TASK_4_4_IMPLEMENTATION_REPORT.md, TASK_4_5_UI_INTEGRATION_REPORT.md, and PHASE4_FINAL_EVALUATION_REPORT.md)*
- **Phase 5:** Legal Knowledge Graph Integration for Cross-Referenced Legal Entities *(Phase 5.0 Architecture & Formal Ontology v2.0.0 Completed; Task 5.1 SQLite Engine Completed; Task 5.1.1 Consistency Refinement Completed; Task 5.1.2 Temporal Tri-State Audit Completed; Task 5.2 Deterministic Extraction Pipeline Completed; Task 5.2.1 Extraction Reconciliation & Semantic Audit Completed; Task 5.3 Graph Population, Verification & Multi-Hop Traversal Layer Completed; Task 5.4 Hybrid Graph-RAG Retrieval & Entity Linking Service Completed with canonical entity linking, context disambiguation, botanical multi-species ambiguity preservation, depth-bounded retrieval d<=2, transparent multi-factor ranking, 28/28 hybrid tests, 394/394 full repo tests passed, 0 contamination, +12.5% Recall@1/MRR improvement; see PHASE5_TASK_5_1_REPORT.md, PHASE5_TASK_5_1_1_REPORT.md, PHASE5_TASK_5_1_2_REPORT.md, PHASE5_TASK_5_2_REPORT.md, PHASE5_TASK_5_2_1_REPORT.md, PHASE5_TASK_5_3_REPORT.md, PHASE5_TASK_5_4_REPORT.md)*
- **Phase 6:** Agentic Multi-Source Orchestration
- **Phase 7:** Multilingual Localization & Bhashini Voice Interface
- **Phase 8:** Deployment, Security Hardening, Continuous Corpus Updates, and Benchmark Evaluation
