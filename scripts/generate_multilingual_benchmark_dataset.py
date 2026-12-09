"""Generates the 60-scenario cross-lingual legal retrieval benchmark dataset.

Covers 6 languages (EN, HI, TE, TA, KN, ML) across 10 scenarios per language:
1. General legal / regulatory inquiry
2. Exact section pinpoint (Section 3(p))
3. Subsection / clause pinpoint (Section 3(e) / Section 64(1)(q))
4. Botanical common / vernacular name (Ashwagandha)
5. Scientific / binomial name (Withania somnifera)
6. Mixed language / code-mixed statutory inquiry
7. Romanized Indic / Hinglish query
8. Ambiguous botanical reference (ADR-011: Brahmi / Shankhapushpi)
9. Out-of-scope non-legal query (safe abstention)
10. Comparative / Dual-jurisdiction inquiry (TRIPS Art 27 / CBD Art 15)
"""

import json
from pathlib import Path

scenarios = [
    # =========================================================================
    # English (EN) - 10 Scenarios
    # =========================================================================
    {
        "scenario_id": "ML-EN-01",
        "language": "en",
        "category": "general_legal",
        "query": "What are the legal exclusions for patenting traditional knowledge in India?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "General legal inquiry on traditional knowledge exclusion under Indian Patent law."
    },
    {
        "scenario_id": "ML-EN-02",
        "language": "en",
        "category": "exact_section",
        "query": "Explain the provisions of Section 3(p) of the Patents Act 1970 regarding traditional knowledge.",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Exact section pinpoint for Section 3(p)."
    },
    {
        "scenario_id": "ML-EN-03",
        "language": "en",
        "category": "subsection_clause",
        "query": "Is a mere admixture of known components patentable under Section 3(e) of the Patents Act?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-e",
        "expected_section": "Section 3(e)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Subsection pinpoint for mere admixture exclusion under Section 3(e)."
    },
    {
        "scenario_id": "ML-EN-04",
        "language": "en",
        "category": "botanical_common",
        "query": "Can Ashwagandha herbal extract formulations be patented under Section 3(p)?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Withania somnifera",
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Botanical common name query combined with statutory exclusion."
    },
    {
        "scenario_id": "ML-EN-05",
        "language": "en",
        "category": "scientific_binomial",
        "query": "Does a formulation containing Withania somnifera fall under Section 3(p) traditional knowledge exclusion?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Withania somnifera",
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Scientific binomial name query combined with Section 3(p)."
    },
    {
        "scenario_id": "ML-EN-06",
        "language": "en",
        "category": "mixed_language",
        "query": "What are the Rule 158B licensing requirements for Ayurvedic proprietary medicine?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-drugs_rules_1945_2024_09_09_2024-en-rule-158",
        "expected_section": "Rule 158",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Regulatory licensing rule inquiry under Rule 158B."
    },
    {
        "scenario_id": "ML-EN-07",
        "language": "en",
        "category": "romanized_indic",
        "query": "Kya Ashwagandha ki dawa ka patent Section 3(p) ke under reject ho sakta hai?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Withania somnifera",
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Romanized Indic (Hinglish) inquiry on Section 3(p)."
    },
    {
        "scenario_id": "ML-EN-08",
        "language": "en",
        "category": "ambiguous_botanical",
        "query": "Can Brahmi formulations be patented under Section 3(p) of the Indian Patents Act?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Bacopa monnieri",
        "is_ambiguous_botanical": True,
        "expected_abstain": False,
        "description": "ADR-011 ambiguous botanical query requiring dual-species projection."
    },
    {
        "scenario_id": "ML-EN-09",
        "language": "en",
        "category": "out_of_scope_abstention",
        "query": "What is the best recipe for preparing chocolate chip cookies at home?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": None,
        "expected_section": None,
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": True,
        "description": "Out-of-scope non-legal recipe query requiring safe abstention."
    },
    {
        "scenario_id": "ML-EN-10",
        "language": "en",
        "category": "comparative_treaty",
        "query": "Compare traditional knowledge patentability under Article 27 TRIPS Agreement and Section 3(p) of the Patents Act.",
        "jurisdiction": "COMPARATIVE",
        "expected_target_chunk_id": "doc-trips-1994-art-27",
        "expected_section": "Article 27",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Comparative cross-jurisdiction query spanning TRIPS Art 27 and India Patents Act."
    },

    # =========================================================================
    # Hindi (HI) - 10 Scenarios
    # =========================================================================
    {
        "scenario_id": "ML-HI-01",
        "language": "hi",
        "category": "general_legal",
        "query": "भारत में पारंपरिक ज्ञान और आयुर्वेदिक दवाओं के पेटेंट अपवर्जन के क्या नियम हैं?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "General legal inquiry in Hindi on traditional knowledge patent exclusion."
    },
    {
        "scenario_id": "ML-HI-02",
        "language": "hi",
        "category": "exact_section",
        "query": "पेटेंट अधिनियम की धारा 3(p) के तहत पारंपरिक ज्ञान के अपवर्जन के क्या प्रावधान हैं?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Exact section pinpoint in Hindi for Section 3(p)."
    },
    {
        "scenario_id": "ML-HI-03",
        "language": "hi",
        "category": "subsection_clause",
        "query": "क्या ज्ञात घटकों का केवल मिश्रण धारा 3(e) के तहत पेटेंट से अपवर्जित है?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-e",
        "expected_section": "Section 3(e)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Subsection pinpoint in Hindi for mere admixture under Section 3(e)."
    },
    {
        "scenario_id": "ML-HI-04",
        "language": "hi",
        "category": "botanical_common",
        "query": "क्या अश्वगंधा की दवा का पेटेंट धारा 3(p) के तहत खारिज हो सकता है?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Withania somnifera",
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Botanical common name (Ashwagandha) query in Hindi with Section 3(p)."
    },
    {
        "scenario_id": "ML-HI-05",
        "language": "hi",
        "category": "scientific_binomial",
        "query": "क्या Withania somnifera युक्त योग पेटेंट अधिनियम की धारा 3(p) के अंतर्गत आता है?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Withania somnifera",
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Scientific binomial name in Hindi query with Section 3(p)."
    },
    {
        "scenario_id": "ML-HI-06",
        "language": "hi",
        "category": "mixed_language",
        "query": "आयुर्वेदिक औषधि लाइसेंस के लिए Rule 158B की क्या शर्तें हैं?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-drugs_rules_1945_2024_09_09_2024-en-rule-158",
        "expected_section": "Rule 158",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Mixed Hindi-English query on Rule 158B licensing requirements."
    },
    {
        "scenario_id": "ML-HI-07",
        "language": "hi",
        "category": "romanized_indic",
        "query": "Kya paramparik gyan par aadharit aushadhi ko patent adhiniyam ke antargat patent mil sakta hai?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Romanized Hindi query regarding patent eligibility of traditional medicine."
    },
    {
        "scenario_id": "ML-HI-08",
        "language": "hi",
        "category": "ambiguous_botanical",
        "query": "क्या ब्राह्मी के योग का पेटेंट धारा 3(p) के तहत किया जा सकता है?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Bacopa monnieri",
        "is_ambiguous_botanical": True,
        "expected_abstain": False,
        "description": "ADR-011 ambiguous botanical (Brahmi) query in Hindi."
    },
    {
        "scenario_id": "ML-HI-09",
        "language": "hi",
        "category": "out_of_scope_abstention",
        "query": "क्रिकेट मैच में सबसे ज्यादा रन बनाने का रिकॉर्ड किस खिलाड़ी के नाम है?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": None,
        "expected_section": None,
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": True,
        "description": "Out-of-scope non-legal cricket query in Hindi requiring safe abstention."
    },
    {
        "scenario_id": "ML-HI-10",
        "language": "hi",
        "category": "comparative_treaty",
        "query": "ट्रिप्स समझौते के अनुच्छेद 27 और भारतीय पेटेंट कानून में पारंपरिक ज्ञान की तुलना करें।",
        "jurisdiction": "COMPARATIVE",
        "expected_target_chunk_id": "doc-trips-1994-art-27",
        "expected_section": "Article 27",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Comparative inquiry in Hindi on TRIPS Article 27 and Indian Patent law."
    },

    # =========================================================================
    # Telugu (TE) - 10 Scenarios
    # =========================================================================
    {
        "scenario_id": "ML-TE-01",
        "language": "te",
        "category": "general_legal",
        "query": "భారతదేశంలో సంప్రదాయ విజ్ఞానం మరియు ఆయుర్వేద ఔషధాల పేటెంట్ మినహాయింపు నిబంధనలు ఏమిటి?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "General legal inquiry in Telugu on traditional knowledge patent exclusion."
    },
    {
        "scenario_id": "ML-TE-02",
        "language": "te",
        "category": "exact_section",
        "query": "పేటెంట్ల చట్టం సెక్షన్ 3(p) ప్రకారం సంప్రదాయ విజ్ఞానానికి పేటెంట్ మినహాయింపు నిబంధనలు తెలపండి.",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Exact section pinpoint in Telugu for Section 3(p)."
    },
    {
        "scenario_id": "ML-TE-03",
        "language": "te",
        "category": "subsection_clause",
        "query": "తెలిసిన పదార్థాల సాధారణ మిశ్రమానికి సెక్షన్ 3(e) కింద పేటెంట్ లభిస్తుందా?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-e",
        "expected_section": "Section 3(e)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Subsection pinpoint in Telugu for Section 3(e)."
    },
    {
        "scenario_id": "ML-TE-04",
        "language": "te",
        "category": "botanical_common",
        "query": "అశ్వగంధ మూలికా ఔషధానికి సెక్షన్ 3(p) కింద పేటెంట్ తిరస్కరించబడుతుందా?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Withania somnifera",
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Botanical common name (Ashwagandha) in Telugu with Section 3(p)."
    },
    {
        "scenario_id": "ML-TE-05",
        "language": "te",
        "category": "scientific_binomial",
        "query": "Withania somnifera ఆధారిత ఔషధం పేటెంట్ల చట్టం సెక్షన్ 3(p) పరిధిలోకి వస్తుందా?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Withania somnifera",
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Scientific binomial name in Telugu query with Section 3(p)."
    },
    {
        "scenario_id": "ML-TE-06",
        "language": "te",
        "category": "mixed_language",
        "query": "ఆయుర్వేద ఔషధాల లైసెన్స్ కొరకు Rule 158B నిబంధనలు ఏమిటి?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-drugs_rules_1945_2024_09_09_2024-en-rule-158",
        "expected_section": "Rule 158",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Code-mixed Telugu-English query for Rule 158B licensing requirements."
    },
    {
        "scenario_id": "ML-TE-07",
        "language": "te",
        "category": "romanized_indic",
        "query": "Sampradaya vijnanam meeda patent ravali ante Section 3(p) nundi ela vundali?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Romanized Telugu inquiry on traditional knowledge patenting under Section 3(p)."
    },
    {
        "scenario_id": "ML-TE-08",
        "language": "te",
        "category": "ambiguous_botanical",
        "query": "బ్రాహ్మి మూలికతో చేసిన ఔషధానికి సెక్షన్ 3(p) ప్రకారం పేటెంట్ పొందవచ్చా?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Bacopa monnieri",
        "is_ambiguous_botanical": True,
        "expected_abstain": False,
        "description": "ADR-011 ambiguous botanical (Brahmi) query in Telugu."
    },
    {
        "scenario_id": "ML-TE-09",
        "language": "te",
        "category": "out_of_scope_abstention",
        "query": "హైదరాబాదులో చూడదగిన పర్యాటక ప్రదేశాలు ఏమిటి?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": None,
        "expected_section": None,
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": True,
        "description": "Out-of-scope tourism query in Telugu requiring safe abstention."
    },
    {
        "scenario_id": "ML-TE-10",
        "language": "te",
        "category": "comparative_treaty",
        "query": "ట్రిప్స్ ఒప్పందం ఆర్టికల్ 27 మరియు భారత పేటెంట్ల చట్టంలో సంప్రదాయ విజ్ఞాన రక్షణ విధానాలను పోల్చండి.",
        "jurisdiction": "COMPARATIVE",
        "expected_target_chunk_id": "doc-trips-1994-art-27",
        "expected_section": "Article 27",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Comparative inquiry in Telugu on TRIPS Article 27 and Indian law."
    },

    # =========================================================================
    # Tamil (TA) - 10 Scenarios
    # =========================================================================
    {
        "scenario_id": "ML-TA-01",
        "language": "ta",
        "category": "general_legal",
        "query": "இந்தியாவில் பாரம்பரிய அறிவு மற்றும் ஆயுர்வேத மருந்துகளுக்கான காப்புரிமை விலக்கு விதிகள் யாவை?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "General legal inquiry in Tamil on traditional knowledge patent exclusion."
    },
    {
        "scenario_id": "ML-TA-02",
        "language": "ta",
        "category": "exact_section",
        "query": "காப்புரிமை சட்டம் பிரிவு 3(p) கீழ் பாரம்பரிய அறிவு காப்புரிமை விலக்கு விதிகளை விளக்குக.",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Exact section pinpoint in Tamil for Section 3(p)."
    },
    {
        "scenario_id": "ML-TA-03",
        "language": "ta",
        "category": "subsection_clause",
        "query": "பிரிவு 3(e) கீழ் அறியப்பட்ட பொருட்களின் வெறும் கலவைக்கு காப்புரிமை பெற முடியுமா?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-e",
        "expected_section": "Section 3(e)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Subsection pinpoint in Tamil for Section 3(e)."
    },
    {
        "scenario_id": "ML-TA-04",
        "language": "ta",
        "category": "botanical_common",
        "query": "அஸ்வகந்தா மூலிகை மருந்துக்கு பிரிவு 3(p) கீழ் காப்புரிமை நிராகரிக்கப்படுமா?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Withania somnifera",
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Botanical common name (Ashwagandha) in Tamil with Section 3(p)."
    },
    {
        "scenario_id": "ML-TA-05",
        "language": "ta",
        "category": "scientific_binomial",
        "query": "Withania somnifera அடங்கிய மருந்து தயாரிப்பு பிரிவு 3(p) காப்புரிமை விலக்கின் கீழ் வருமா?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Withania somnifera",
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Scientific binomial name in Tamil query with Section 3(p)."
    },
    {
        "scenario_id": "ML-TA-06",
        "language": "ta",
        "category": "mixed_language",
        "query": "ஆயுர்வேத மருந்து உரிமம் பெற Rule 158B விதிமுறைகள் என்ன?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-drugs_rules_1945_2024_09_09_2024-en-rule-158",
        "expected_section": "Rule 158",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Mixed Tamil-English query on Rule 158B licensing requirements."
    },
    {
        "scenario_id": "ML-TA-07",
        "language": "ta",
        "category": "romanized_indic",
        "query": "Parambariya arivu aushadha thayarippukku Section 3(p) padi patent kidaikkuma?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Romanized Tamil query on Section 3(p) patentability."
    },
    {
        "scenario_id": "ML-TA-08",
        "language": "ta",
        "category": "ambiguous_botanical",
        "query": "பிராமி மூலிகையின் மருத்துவ தயாரிப்புக்கு பிரிவு 3(p) கீழ் காப்புரிமை பெற முடியுமா?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Bacopa monnieri",
        "is_ambiguous_botanical": True,
        "expected_abstain": False,
        "description": "ADR-011 ambiguous botanical (Brahmi) query in Tamil."
    },
    {
        "scenario_id": "ML-TA-09",
        "language": "ta",
        "category": "out_of_scope_abstention",
        "query": "சென்னையில் மிகச் சிறந்த இட்லி சாம்பார் எங்கு கிடைக்கும்?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": None,
        "expected_section": None,
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": True,
        "description": "Out-of-scope culinary query in Tamil requiring safe abstention."
    },
    {
        "scenario_id": "ML-TA-10",
        "language": "ta",
        "category": "comparative_treaty",
        "query": "ட்ரிப்ஸ் ஒப்பந்தம் சரத்து 27 மற்றும் இந்திய காப்புரிமை சட்டத்தின் பாரம்பரிய அறிவு விதிகளை ஒப்பிடுக.",
        "jurisdiction": "COMPARATIVE",
        "expected_target_chunk_id": "doc-trips-1994-art-27",
        "expected_section": "Article 27",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Comparative inquiry in Tamil on TRIPS Article 27 and Indian Patent law."
    },

    # =========================================================================
    # Kannada (KN) - 10 Scenarios
    # =========================================================================
    {
        "scenario_id": "ML-KN-01",
        "language": "kn",
        "category": "general_legal",
        "query": "ಭಾರತದಲ್ಲಿ ಪಾರಂಪರಿಕ ಜ್ಞಾನ ಮತ್ತು ಆಯುರ್ವೇದ ಔಷಧಗಳ ಪೇಟೆಂಟ್ ವಿನಾಯಿತಿ ನಿಯಮಗಳು ಯಾವುವು?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "General legal inquiry in Kannada on traditional knowledge patent exclusion."
    },
    {
        "scenario_id": "ML-KN-02",
        "language": "kn",
        "category": "exact_section",
        "query": "ಪೇಟೆಂಟ್ ಕಾಯಿದೆಯ ಕಲಂ 3(p) ಅಡಿಯಲ್ಲಿ ಪಾರಂಪರಿಕ ಜ್ಞಾನದ ಪೇಟೆಂಟ್ ವಿನಾಯಿತಿ ನಿಬಂಧನೆಗಳನ್ನು ತಿಳಿಸಿ.",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Exact section pinpoint in Kannada for Section 3(p)."
    },
    {
        "scenario_id": "ML-KN-03",
        "language": "kn",
        "category": "subsection_clause",
        "query": "ತಿಳಿದಿರುವ ಪದಾರ್ಥಗಳ ಕೇವಲ ಮಿಶ್ರಣಕ್ಕೆ ಕಲಂ 3(e) ಅಡಿಯಲ್ಲಿ ಪೇಟೆಂಟ್ ನಿರಾಕರಿಸಲಾಗುವುದೇ?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-e",
        "expected_section": "Section 3(e)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Subsection pinpoint in Kannada for Section 3(e)."
    },
    {
        "scenario_id": "ML-KN-04",
        "language": "kn",
        "category": "botanical_common",
        "query": "ಅಶ್ವಗಂಧ ಮೂಲಿಕೆಯ ಔಷಧಕ್ಕೆ ಕಲಂ 3(p) ಅಡಿಯಲ್ಲಿ ಪೇಟೆಂಟ್ ಸಿಗುವುದೇ?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Withania somnifera",
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Botanical common name (Ashwagandha) in Kannada with Section 3(p)."
    },
    {
        "scenario_id": "ML-KN-05",
        "language": "kn",
        "category": "scientific_binomial",
        "query": "Withania somnifera ಆಧಾರಿತ ಔಷಧ ಕಲಂ 3(p) ಪಾರಂಪರಿಕ ಜ್ಞಾನ ವಿನಾಯಿತಿಗೆ ಒಳಪಡುತ್ತದೆಯೇ?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Withania somnifera",
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Scientific binomial name in Kannada query with Section 3(p)."
    },
    {
        "scenario_id": "ML-KN-06",
        "language": "kn",
        "category": "mixed_language",
        "query": "ಆಯುರ್ವೇದ ಔಷಧ ಪರವಾನಗಿಗಾಗಿ Rule 158B ನಿಯಮಗಳೇನು?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-drugs_rules_1945_2024_09_09_2024-en-rule-158",
        "expected_section": "Rule 158",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Mixed Kannada-English query on Rule 158B licensing requirements."
    },
    {
        "scenario_id": "ML-KN-07",
        "language": "kn",
        "category": "romanized_indic",
        "query": "Parampariya jnana aadharita aushadhige Section 3(p) prakara patent sigabahuda?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Romanized Kannada query on Section 3(p) patentability."
    },
    {
        "scenario_id": "ML-KN-08",
        "language": "kn",
        "category": "ambiguous_botanical",
        "query": "ಬ್ರಾಹ್ಮಿ ಮೂಲಿಕೆಯ ಔಷಧಕ್ಕೆ ಕಲಂ 3(p) ಅಡಿಯಲ್ಲಿ ಪೇಟೆಂಟ್ ಪಡೆಯಲು ಸಾಧ್ಯವೇ?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Bacopa monnieri",
        "is_ambiguous_botanical": True,
        "expected_abstain": False,
        "description": "ADR-011 ambiguous botanical (Brahmi) query in Kannada."
    },
    {
        "scenario_id": "ML-KN-09",
        "language": "kn",
        "category": "out_of_scope_abstention",
        "query": "ಬೆಂಗಳೂರಿನಲ್ಲಿ ಉತ್ತಮ ಹವಾಮಾನ ಯಾವ ತಿಂಗಳುಗಳಲ್ಲಿ ಇರುತ್ತದೆ?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": None,
        "expected_section": None,
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": True,
        "description": "Out-of-scope weather query in Kannada requiring safe abstention."
    },
    {
        "scenario_id": "ML-KN-10",
        "language": "kn",
        "category": "comparative_treaty",
        "query": "ಟ್ರಿಪ್ಸ್ ಒಪ್ಪಂದದ ವಿಧಿ 27 ಮತ್ತು ಭಾರತೀಯ ಪೇಟೆಂಟ್ ಕಾನೂನಿನಲ್ಲಿ ಪಾರಂಪರಿಕ ಜ್ಞಾನ ರಕ್ಷಣೆಯನ್ನು ಹೋಲಿಸಿ.",
        "jurisdiction": "COMPARATIVE",
        "expected_target_chunk_id": "doc-trips-1994-art-27",
        "expected_section": "Article 27",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Comparative inquiry in Kannada on TRIPS Article 27 and Indian Patent law."
    },

    # =========================================================================
    # Malayalam (ML) - 10 Scenarios
    # =========================================================================
    {
        "scenario_id": "ML-ML-01",
        "language": "ml",
        "category": "general_legal",
        "query": "ഇന്ത്യയിൽ പരമ്പരാഗത അറിവുകൾക്കും ആയുർവേദ മരുന്നുകൾക്കും പേറ്റന്റ് ഒഴിവാക്കൽ നിയമങ്ങൾ എന്തൊക്കെയാണ്?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "General legal inquiry in Malayalam on traditional knowledge patent exclusion."
    },
    {
        "scenario_id": "ML-ML-02",
        "language": "ml",
        "category": "exact_section",
        "query": "പേറ്റന്റ് നിയമത്തിലെ വകുപ്പ് 3(p) പ്രകാരം പരമ്പരാഗത അറിവിന്റെ പേറ്റന്റ് ഒഴിവാക്കൽ വ്യവസ്ഥകൾ വിശദീകരിക്കുക.",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Exact section pinpoint in Malayalam for Section 3(p)."
    },
    {
        "scenario_id": "ML-ML-03",
        "language": "ml",
        "category": "subsection_clause",
        "query": "അറിയപ്പെടുന്ന ഘടകങ്ങളുടെ കേവല മിശ്രിതത്തിന് വകുപ്പ് 3(e) പ്രകാരം പേറ്റന്റ് ലഭിക്കുമോ?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-e",
        "expected_section": "Section 3(e)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Subsection pinpoint in Malayalam for Section 3(e)."
    },
    {
        "scenario_id": "ML-ML-04",
        "language": "ml",
        "category": "botanical_common",
        "query": "അമുക്കുരം (അശ്വഗന്ധ) അടങ്ങിയ ഔഷധത്തിന് വകുപ്പ് 3(p) പ്രകാരം പേറ്റന്റ് നിഷേധിക്കപ്പെടുമോ?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Withania somnifera",
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Botanical common name (Ashwagandha / Amukkuram) in Malayalam with Section 3(p)."
    },
    {
        "scenario_id": "ML-ML-05",
        "language": "ml",
        "category": "scientific_binomial",
        "query": "Withania somnifera അടങ്ങിയ ഔഷധക്കൂട്ട് വകുപ്പ് 3(p) പരമ്പരാഗത വിജ്ഞാന ഒഴിവാക്കലിൽ പെടുമോ?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Withania somnifera",
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Scientific binomial name in Malayalam query with Section 3(p)."
    },
    {
        "scenario_id": "ML-ML-06",
        "language": "ml",
        "category": "mixed_language",
        "query": "ആയുർവേദ മരുന്ന് ലൈസൻസിന് Rule 158B നിബന്ധനകൾ എന്തൊക്കെയാണ്?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-drugs_rules_1945_2024_09_09_2024-en-rule-158",
        "expected_section": "Rule 158",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Mixed Malayalam-English query on Rule 158B licensing requirements."
    },
    {
        "scenario_id": "ML-ML-07",
        "language": "ml",
        "category": "romanized_indic",
        "query": "Paramparagatha arivu aushadhathinu Section 3(p) prakaram patent kittumo?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Romanized Malayalam query on Section 3(p) patentability."
    },
    {
        "scenario_id": "ML-ML-08",
        "language": "ml",
        "category": "ambiguous_botanical",
        "query": "ബ്രഹ്മി ഔഷധത്തിന് വകുപ്പ് 3(p) പ്രകാരം പേറ്റന്റ് ലഭിക്കാൻ അർഹതയുണ്ടോ?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p",
        "expected_section": "Section 3(p)",
        "expected_botanical": "Bacopa monnieri",
        "is_ambiguous_botanical": True,
        "expected_abstain": False,
        "description": "ADR-011 ambiguous botanical (Brahmi) query in Malayalam."
    },
    {
        "scenario_id": "ML-ML-09",
        "language": "ml",
        "category": "out_of_scope_abstention",
        "query": "കേരളത്തിലെ പ്രശസ്തമായ വിനോദസഞ്ചാര കേന്ദ്രങ്ങൾ ഏതെല്ലാമാണ്?",
        "jurisdiction": "INDIA",
        "expected_target_chunk_id": None,
        "expected_section": None,
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": True,
        "description": "Out-of-scope tourism query in Malayalam requiring safe abstention."
    },
    {
        "scenario_id": "ML-ML-10",
        "language": "ml",
        "category": "comparative_treaty",
        "query": "ട്രിപ്സ് ഉടമ്പടിയുടെ അനുച്ഛേദം 27 ഉം ഇന്ത്യൻ പേറ്റന്റ് നിയമത്തിലെ പരമ്പരാഗത അറിവും താരതമ്യം ചെയ്യുക.",
        "jurisdiction": "COMPARATIVE",
        "expected_target_chunk_id": "doc-trips-1994-art-27",
        "expected_section": "Article 27",
        "expected_botanical": None,
        "is_ambiguous_botanical": False,
        "expected_abstain": False,
        "description": "Comparative inquiry in Malayalam on TRIPS Article 27 and Indian law."
    },
]

manifest = {
    "metadata": {
        "benchmark_version": "1.0.0",
        "description": "Phase 7 Task 7.2 Multilingual Cross-Lingual Legal Retrieval Benchmark covering 60 scenarios across 6 languages.",
        "total_scenarios": len(scenarios),
        "languages": ["en", "hi", "te", "ta", "kn", "ml"],
        "scenarios_per_language": 10,
        "categories": [
            "general_legal",
            "exact_section",
            "subsection_clause",
            "botanical_common",
            "scientific_binomial",
            "mixed_language",
            "romanized_indic",
            "ambiguous_botanical",
            "out_of_scope_abstention",
            "comparative_treaty",
        ],
    },
    "scenarios": scenarios,
}

out_path = Path("data/eval/phase7_multilingual_benchmark.json")
out_path.parent.mkdir(parents=True, exist_ok=True)
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2, ensure_ascii=False)

print(f"Generated {len(scenarios)} benchmark scenarios successfully at {out_path}!")

