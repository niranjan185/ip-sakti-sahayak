"""Botanical entity governance package.

Provides canonical normalization, multi-species ambiguity handling, and cross-referencing
against PCIM&H pharmacopoeial standards and BSI taxonomic checklists.
"""

from backend.app.services.botanical.entity_governance import BotanicalEntityGovernanceService

__all__ = ["BotanicalEntityGovernanceService"]

