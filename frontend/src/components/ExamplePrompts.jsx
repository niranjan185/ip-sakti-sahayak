import React from 'react';
import {
  ScrollText,
  Leaf,
  Landmark,
  BookOpen,
  Tag,
  ShieldAlert,
  Globe,
  Handshake,
  Scale,
  FlaskConical,
  Ban,
  ArrowUpRight,
} from 'lucide-react';

const INDIA_GENERAL_EXAMPLES = [
  {
    label: 'Section 3(p) Patent Exclusion',
    icon: ScrollText,
    query: 'Which provision of the Patents Act excludes traditional knowledge from patentability?',
  },
  {
    label: 'NBA Approval under Section 6',
    icon: Leaf,
    query: 'When is approval from the National Biodiversity Authority required under Section 6 of the Biological Diversity Act?',
  },
  {
    label: 'Patent Authority in India',
    icon: Landmark,
    query: 'Which authority is responsible for patent applications in India?',
  },
  {
    label: 'Classical Ayurvedic Texts',
    icon: BookOpen,
    query: 'Which classical authoritative books are listed for Ayurveda in the First Schedule?',
  },
  {
    label: 'Ayurveda Aahara Labelling',
    icon: Tag,
    query: 'What are the labelling requirements for Ayurveda Aahara?',
  },
  {
    label: 'Out-of-Scope (Safe Abstention)',
    icon: ShieldAlert,
    query: 'What are the real estate zoning regulations in France?',
  },
];

const INTERNATIONAL_EXAMPLES = [
  {
    label: 'TRIPS Art. 27 Patentable Subject Matter',
    icon: Globe,
    query: 'What are the patentability criteria and permissible subject-matter exclusions under TRIPS Article 27?',
  },
  {
    label: 'CBD Art. 15 Sovereign Rights & PIC',
    icon: Leaf,
    query: 'What are the sovereign rights and prior informed consent requirements under Article 15 of the CBD?',
  },
  {
    label: 'Nagoya Protocol Benefit-Sharing',
    icon: Handshake,
    query: 'What are the core obligations for fair and equitable benefit sharing under the Nagoya Protocol?',
  },
  {
    label: 'WIPO GRATK Mandatory Disclosure',
    icon: ScrollText,
    query: 'What are the patent applicant disclosure requirements for genetic resources under the WIPO GRATK Treaty?',
  },
  {
    label: 'TRIPS Art. 8 Public Health & Nutrition',
    icon: Scale,
    query: 'How does TRIPS Article 8 address public health, nutrition, and public interest principles?',
  },
  {
    label: 'Treaty Territoriality (Abstention check)',
    icon: ShieldAlert,
    query: 'Does the TRIPS Agreement directly grant an enforceable patent in India without domestic statutory enactment?',
  },
];

const COMPARATIVE_EXAMPLES = [
  {
    label: 'Section 3(p) vs TRIPS Art. 27',
    icon: Scale,
    query: 'How does Indian Patents Act Section 3(p) compare with TRIPS Article 27 regarding patentability of traditional knowledge?',
  },
  {
    label: 'NBA Section 6 vs CBD Art. 15 & Nagoya',
    icon: Leaf,
    query: 'Compare the access approval requirements under Indian Biological Diversity Act Section 6 with CBD Article 15 and Nagoya Protocol.',
  },
  {
    label: 'Indian Section 10 vs WIPO GRATK Art. 3',
    icon: FlaskConical,
    query: 'Compare patent application disclosure requirements for biological resources under Indian Section 10 vs WIPO GRATK Treaty Article 3.',
  },
  {
    label: 'Indian ABS vs CBD Art. 8(j) Traditional Knowledge',
    icon: Handshake,
    query: 'How do Indian ABS provisions align with Article 8(j) of the Convention on Biological Diversity regarding traditional knowledge?',
  },
  {
    label: 'Treaty Non-Self-Execution & Domestic Primacy',
    icon: Landmark,
    query: 'If an international treaty provides an exception, can an Ayurvedic applicant rely on it in India without domestic statutory implementation?',
  },
];

const CATEGORY_EXAMPLES = {
  classical_generic_asu: [
    {
      label: 'First Schedule Classical Books',
      icon: BookOpen,
      query: 'Which classical authoritative books are listed for Ayurveda in the First Schedule?',
    },
    {
      label: 'Section 3(p) Patent Exclusion',
      icon: ScrollText,
      query: 'Which provision of the Patents Act excludes traditional knowledge from patentability?',
    },
    {
      label: 'Rule 158B ASU Licensing',
      icon: Landmark,
      query: 'What are the manufacturing licensing requirements under Rule 158B for classical Ayurvedic formulations?',
    },
  ],
  patent_proprietary_asu: [
    {
      label: 'Proprietary ASU Safety & Efficacy',
      icon: FlaskConical,
      query: 'What safety and efficacy evidence is required under Rule 158B Table II(B) for proprietary ASU medicines?',
    },
    {
      label: 'Patentability under Section 3(e)',
      icon: ScrollText,
      query: 'Which section of the Patents Act excludes a substance obtained by a mere admixture resulting only in aggregation of properties?',
    },
    {
      label: 'Rule 157 Manufacturing Conditions',
      icon: Landmark,
      query: 'What are the conditions for the grant or renewal of a license in Form 25D under Rule 157?',
    },
  ],
  phytopharmaceutical: [
    {
      label: 'Rule 2(eb) Phytopharmaceutical Definition',
      icon: FlaskConical,
      query: 'What is the statutory definition of a phytopharmaceutical drug under Rule 2(eb) of the Drugs Rules?',
    },
    {
      label: 'Schedule M Part VI Requirements',
      icon: BookOpen,
      query: 'What are the preclinical safety and clinical trial requirements under Schedule M Part VI for phytopharmaceutical drugs?',
    },
  ],
  ayurveda_aahar: [
    {
      label: 'Ayurveda Aahara Labelling',
      icon: Tag,
      query: 'What are the labelling requirements for Ayurveda Aahara?',
    },
    {
      label: 'Disease Claim Prohibition',
      icon: Ban,
      query: 'Can an Ayurveda Aahar product claim to cure or mitigate specific diseases?',
    },
  ],
  asu_cosmetic: [
    {
      label: 'Saundarya Prasadak Scope',
      icon: Leaf,
      query: 'What is the statutory regulatory framework for Ayurvedic cosmetics under Chapter IV-A?',
    },
    {
      label: 'Cosmetic Claim Boundaries',
      icon: Ban,
      query: 'What restrictions apply to disease treatment claims on Ayurvedic cosmetics?',
    },
  ],
};

export default function ExamplePrompts({
  onSelectPrompt,
  disabled,
  activeCategoryId = null,
  activeJurisdiction = 'INDIA',
}) {
  let prompts = INDIA_GENERAL_EXAMPLES;
  let title = 'Suggested Indian Statutory & Regulatory Inquiries';

  if (activeJurisdiction === 'INTERNATIONAL') {
    prompts = INTERNATIONAL_EXAMPLES;
    title = 'Suggested International Treaty & Framework Inquiries';
  } else if (activeJurisdiction === 'COMPARATIVE') {
    prompts = COMPARATIVE_EXAMPLES;
    title = 'Suggested Cross-Jurisdictional Comparative Inquiries';
  } else if (activeCategoryId && CATEGORY_EXAMPLES[activeCategoryId]) {
    prompts = CATEGORY_EXAMPLES[activeCategoryId];
    title = `Suggested Inquiries for Active Formulation Category (${prompts.length})`;
  }

  return (
    <div className="example-prompts-container">
      <div className="example-prompts-header-row">
        <p className="example-prompts-title">{title}</p>
        <span className="example-prompts-jur-tag">Scope: {activeJurisdiction}</span>
      </div>
      <div className="example-prompts-grid">
        {prompts.map((item, idx) => {
          const IconComp = item.icon;
          return (
            <button
              key={idx}
              className="example-prompt-chip"
              onClick={() => onSelectPrompt(item.query)}
              disabled={disabled}
              type="button"
            >
              <span className="chip-icon-wrap" aria-hidden="true">
                <IconComp size={15} strokeWidth={2} />
              </span>
              <div className="chip-text-col">
                <span className="chip-label">{item.label}</span>
                <span className="chip-preview">{item.query}</span>
              </div>
              <ArrowUpRight size={14} className="chip-arrow" aria-hidden="true" />
            </button>
          );
        })}
      </div>
    </div>
  );
}
