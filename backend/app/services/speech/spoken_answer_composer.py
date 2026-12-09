"""Spoken Legal Answer Composition Service.

Orchestrates conversion of grounded markdown legal answers into speech-ready representations,
applies localized spoken disclaimers with configurable placement, and bounds segments for
sequential Text-to-Speech synthesis.
"""

import logging
from typing import List, Optional

from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.speech import (
    ComposedSpokenAnswer,
    DisclaimerPlacement,
    SpokenAnswerCompositionRequest,
)
from backend.app.services.speech.spoken_disclaimers import SpokenDisclaimerService
from backend.app.services.speech.spoken_text_formatter import SpokenTextFormatter

logger = logging.getLogger(__name__)


class SpokenAnswerComposer:
    """Composes speech-ready legal answers with localized disclaimers and bounded segments."""

    def __init__(
        self,
        formatter: Optional[SpokenTextFormatter] = None,
        disclaimer_service: Optional[SpokenDisclaimerService] = None,
    ):
        self.formatter = formatter or SpokenTextFormatter()
        self.disclaimer_service = disclaimer_service or SpokenDisclaimerService()

    def compose_spoken_answer(
        self,
        request: SpokenAnswerCompositionRequest,
    ) -> ComposedSpokenAnswer:
        """Compose a speech-ready legal answer with localized disclaimers.

        Placement Options:
        - SEPARATE (Default): Answer and disclaimer are prepared as distinct playable segments.
        - BEFORE: Disclaimer is spoken first as the leading segment before the substantive answer.
        - NONE: Disclaimers are omitted from the answer stream (retained in metadata only).
        """
        # 1. Format raw markdown legal text into speech-ready prose
        formatted_answer = self.formatter.format_for_speech(
            text=request.text,
            language=request.language,
        )

        # 2. Retrieve localized spoken disclaimer
        disclaimer_response = self.disclaimer_service.get_disclaimer(language=request.language)
        disclaimer_text = disclaimer_response.disclaimer_text

        # 3. Segment the substantive answer into bounded chunks (<= max_segment_chars)
        answer_segments = self.formatter.segment_spoken_text(
            text=formatted_answer,
            max_chars=request.max_segment_chars,
        )

        # 4. Segment the disclaimer text
        disclaimer_segments = self.formatter.segment_spoken_text(
            text=disclaimer_text,
            max_chars=request.max_segment_chars,
        )

        # 5. Handle disclaimer placement
        if request.disclaimer_placement == DisclaimerPlacement.BEFORE:
            # Combine disclaimer at the front
            full_speech_text = f"{disclaimer_text}\n\n{formatted_answer}"
            final_segments = disclaimer_segments + answer_segments
        elif request.disclaimer_placement == DisclaimerPlacement.SEPARATE:
            # Answer segments remain pure; disclaimer available separately
            full_speech_text = formatted_answer
            final_segments = answer_segments
        else:  # DisclaimerPlacement.NONE
            full_speech_text = formatted_answer
            final_segments = answer_segments

        total_chars = sum(len(seg) for seg in final_segments)

        return ComposedSpokenAnswer(
            language=request.language,
            speech_text=full_speech_text,
            segments=final_segments,
            disclaimer_text=disclaimer_text,
            disclaimer_placement=request.disclaimer_placement,
            disclaimer_segments=disclaimer_segments,
            transitions_included=request.include_transitions,
            segment_count=len(final_segments),
            total_characters=total_chars,
            disclaimer_review_status={
                "human_reviewed": disclaimer_response.human_reviewed,
                "review_status": disclaimer_response.review_status,
                "semantic_points": disclaimer_response.semantic_points,
            },
        )
