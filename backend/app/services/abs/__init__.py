"""Access and Benefit-Sharing (ABS) services package.

Provides deterministic statutory pathway assessment, applicant classification,
and exemption evaluation under the Biological Diversity Act, 2002 framework.
"""

from backend.app.services.abs.decision_engine import ABSDecisionEngine, get_abs_decision_engine

__all__ = ["ABSDecisionEngine", "get_abs_decision_engine"]

