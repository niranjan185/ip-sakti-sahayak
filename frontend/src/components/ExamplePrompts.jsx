import React from 'react';

const EXAMPLES = [
  {
    label: 'Section 3(p) Patent Exclusion',
    icon: '📜',
    query: 'Which provision of the Patents Act excludes traditional knowledge from patentability?',
  },
  {
    label: 'Patent Authority in India',
    icon: '🏛️',
    query: 'Which authority is responsible for patent applications in India?',
  },
  {
    label: 'Classical Ayurvedic Texts',
    icon: '🌿',
    query: 'Which classical authoritative books are listed for Ayurveda in the First Schedule?',
  },
  {
    label: 'Ayurveda Aahara Labelling',
    icon: '🏷️',
    query: 'What are the labelling requirements for Ayurveda Aahara?',
  },
  {
    label: 'Out-of-Scope (Abstention)',
    icon: '🌍',
    query: 'What are the real estate zoning regulations in France?',
  },
];

export default function ExamplePrompts({ onSelectPrompt, disabled }) {
  return (
    <div className="example-prompts-container">
      <p className="example-prompts-title">Curated Example Queries:</p>
      <div className="example-prompts-list">
        {EXAMPLES.map((item, idx) => (
          <button
            key={idx}
            className="example-prompt-chip"
            onClick={() => onSelectPrompt(item.query)}
            disabled={disabled}
            type="button"
          >
            <span className="chip-icon">{item.icon}</span>
            <span className="chip-label">{item.label}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
