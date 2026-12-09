"""Response parser for Bhashini Dhruva ASR and TTS inference payloads."""

import base64
import logging
from typing import Any, Dict, Optional, Tuple

from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.speech import (
    AudioMimeType,
    SpeechProcessingStatus,
    SynthesisResponse,
    TranscriptionResponse,
)
from backend.app.services.speech.exceptions import ProviderInferenceError

logger = logging.getLogger(__name__)


class BhashiniResponseParser:
    """Parses, sanitizes, and validates responses returned by Bhashini Dhruva inference."""

    MAX_AUDIO_OUTPUT_BYTES = 10 * 1024 * 1024  # 10 MB

    def parse_asr_response(
        self,
        response_data: Dict[str, Any],
        language: LanguageCode,
        duration_seconds: Optional[float] = None,
    ) -> TranscriptionResponse:
        """Parse Automatic Speech Recognition (ASR) inference response.

        Args:
            response_data: Raw JSON payload from Dhruva compute endpoint.
            language: Requested LanguageCode.
            duration_seconds: Original audio clip duration.

        Returns:
            TranscriptionResponse with extracted transcript and optional genuine confidence.

        Raises:
            ProviderInferenceError: If response is malformed or missing output data.
        """
        if not isinstance(response_data, dict):
            raise ProviderInferenceError(
                provider_id="bhashini",
                detail="Malformed ASR response: expected JSON object.",
            )

        pipeline_resp = response_data.get("pipelineResponse")
        if not pipeline_resp or not isinstance(pipeline_resp, list):
            raise ProviderInferenceError(
                provider_id="bhashini",
                detail="ASR response missing 'pipelineResponse' list.",
            )

        # Locate ASR task response
        asr_item = None
        for item in pipeline_resp:
            if isinstance(item, dict) and item.get("taskType") in ("asr", "audio-lang-detection"):
                asr_item = item
                break

        if not asr_item:
            # Fallback to first item if single-task response
            asr_item = pipeline_resp[0] if pipeline_resp else {}

        output_list = asr_item.get("output", [])
        if not output_list or not isinstance(output_list, list):
            raise ProviderInferenceError(
                provider_id="bhashini",
                detail="ASR response missing 'output' list.",
            )

        output_entry = output_list[0]
        if not isinstance(output_entry, dict):
            raise ProviderInferenceError(
                provider_id="bhashini",
                detail="Malformed output item in ASR response.",
            )

        # Extract transcript from 'source' or fallback to 'target' or 'transcript'
        transcript = (
            output_entry.get("source")
            or output_entry.get("target")
            or output_entry.get("transcript")
            or ""
        ).strip()

        # Extract genuine confidence ONLY if supplied by provider (never fabricate!)
        raw_confidence = output_entry.get("confidence")
        confidence_val: Optional[float] = None
        if raw_confidence is not None:
            try:
                cf = float(raw_confidence)
                if 0.0 <= cf <= 1.0:
                    confidence_val = round(cf, 3)
            except (ValueError, TypeError):
                confidence_val = None

        return TranscriptionResponse(
            transcript=transcript,
            language=language,
            confidence=confidence_val,
            provider_id="bhashini",
            duration_seconds=duration_seconds,
            status=SpeechProcessingStatus.SUCCESS,
            is_mock=False,
        )

    def parse_tts_response(
        self,
        response_data: Dict[str, Any],
        language: LanguageCode,
        character_count: int,
    ) -> SynthesisResponse:
        """Parse Text-to-Speech (TTS) inference response.

        Args:
            response_data: Raw JSON payload from Dhruva compute endpoint.
            language: Target LanguageCode.
            character_count: Number of input characters.

        Returns:
            SynthesisResponse with validated base64 audio payload.

        Raises:
            ProviderInferenceError: If response is malformed, base64 is corrupt, or audio exceeds size.
        """
        if not isinstance(response_data, dict):
            raise ProviderInferenceError(
                provider_id="bhashini",
                detail="Malformed TTS response: expected JSON object.",
            )

        pipeline_resp = response_data.get("pipelineResponse")
        if not pipeline_resp or not isinstance(pipeline_resp, list):
            raise ProviderInferenceError(
                provider_id="bhashini",
                detail="TTS response missing 'pipelineResponse' list.",
            )

        tts_item = None
        for item in pipeline_resp:
            if isinstance(item, dict) and item.get("taskType") == "tts":
                tts_item = item
                break

        if not tts_item:
            tts_item = pipeline_resp[0] if pipeline_resp else {}

        audio_list = tts_item.get("audio", [])
        if not audio_list or not isinstance(audio_list, list):
            raise ProviderInferenceError(
                provider_id="bhashini",
                detail="TTS response missing 'audio' list.",
            )

        audio_entry = audio_list[0]
        if not isinstance(audio_entry, dict):
            raise ProviderInferenceError(
                provider_id="bhashini",
                detail="Malformed audio item in TTS response.",
            )

        b64_content = audio_entry.get("audioContent", "")
        if not b64_content or not isinstance(b64_content, str):
            raise ProviderInferenceError(
                provider_id="bhashini",
                detail="TTS response missing 'audioContent' base64 string.",
            )

        # Validate base64 decodability and output size
        try:
            raw_audio = base64.b64decode(b64_content, validate=True)
            if not raw_audio:
                raise ValueError("Decoded audio buffer is empty.")
        except Exception as b64_err:
            raise ProviderInferenceError(
                provider_id="bhashini",
                detail=f"Failed to decode base64 audio content from TTS response: {b64_err}",
            )

        if len(raw_audio) > self.MAX_AUDIO_OUTPUT_BYTES:
            raise ProviderInferenceError(
                provider_id="bhashini",
                detail=f"Synthesized audio size ({len(raw_audio)} bytes) exceeds maximum allowable limit.",
            )

        # Determine audio MIME type from header magic bytes
        mime_type = AudioMimeType.WAV
        if raw_audio.startswith(b"ID3") or raw_audio.startswith(b"\xff\xfb"):
            mime_type = AudioMimeType.MP3
        elif raw_audio.startswith(b"RIFF") and b"WAVE" in raw_audio[:12]:
            mime_type = AudioMimeType.WAV

        # Approximate duration based on bytes (16kHz 16-bit mono = 32000 bytes/sec)
        dur = max(0.5, round(len(raw_audio) / 32000.0, 2))

        return SynthesisResponse(
            audio_base64=b64_content,
            mime_type=mime_type,
            sampling_rate=16000,
            provider_id="bhashini",
            character_count=character_count,
            duration_seconds=dur,
            status=SpeechProcessingStatus.SUCCESS,
            is_mock=False,
        )
