import React from 'react';
import { Scale } from 'lucide-react';

/**
 * Standardized legal and statutory disclaimers component.
 * Displays mandatory non-adjudication, non-calculation, and research-only legal notices.
 */
export default function LegalDisclaimer({
  type = 'prior-art',
  customText = null,
  corpusLimitation = null,
}) {
  const getStandardDisclaimer = () => {
    switch (type) {
      case 'prior-art':
        return (
          <>
            <strong>Statutory Non-Adjudication Notice:</strong> These results identify potentially relevant documentary
            evidence for research purposes only. They do not establish novelty, non-novelty, patentability, inventive
            step, freedom to operate, infringement, or legal rights. Statutory provisions Section 3(p), Section 3(e),
            and Section 3(d) belong to the <strong>Indian Patents Act, 1970</strong> (not the Biological Diversity Act).
            A qualified patent professional must conduct the appropriate legal assessment.
          </>
        );
      case 'abs':
        return (
          <>
            <strong>Informational ABS Decision Support Notice:</strong> This assessment provides preliminary statutory
            guidance based on the Biological Diversity Act, 2002 (as amended by Act 10 of 2023) and Biological
            Diversity Rules. It does not constitute official approval, clearance, or certification from the National
            Biodiversity Authority (NBA) or State Biodiversity Boards (SBBs). Formal applications must be submitted
            through the official NBA / SBB online portals.
          </>
        );
      case 'classical':
        return (
          <>
            <strong>Classical Literature &amp; Clinical Non-Equivalence Notice:</strong> Classical textual formulations,
            botanical ingredients, and indications (<em>Roga Rogadhikara</em>) reflect historical pharmacopoeial evidence
            from the First Schedule of the Drugs &amp; Cosmetics Act, 1940 and official PCIM&amp;H pharmacopoeias. Compositional
            comparisons do not imply clinical superiority, therapeutic interchangeability, or contemporary medical
            efficacy. Consult a registered Ayurvedic medical practitioner for personal health advice.
          </>
        );
      default:
        return (
          <>
            <strong>General Legal Disclaimer:</strong> IP-SAKTI Sahayak is an informational legal and regulatory
            research system. Outputs do not constitute formal legal counsel, patentability opinions, or regulatory
            approvals.
          </>
        );
    }
  };

  return (
    <div className="legal-disclaimer-wrapper">
      <div className="disclaimer-content">
        <Scale size={17} strokeWidth={2} className="disclaimer-icon" aria-hidden="true" />
        <div className="disclaimer-text">
          <p>{customText || getStandardDisclaimer()}</p>
          {corpusLimitation && (
            <p className="disclaimer-corpus-limitation">
              <em>{corpusLimitation}</em>
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
