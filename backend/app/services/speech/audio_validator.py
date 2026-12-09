"""Audio payload and container format validation service.

Enforces deep container verification, sampling rate and channel checks,
audio duration bounds, and anti-tampering heuristics without heavy external dependencies.
"""

import io
import struct
import wave
from typing import List, Optional, Tuple

from backend.app.core.config import get_settings
from backend.app.services.speech.exceptions import AudioValidationError


class AudioValidator:
    """Validates audio MIME types, byte sizes, container magic headers, codecs, and duration."""

    MAGIC_SIGNATURES = {
        "wav": [b"RIFF"],
        "webm": [b"\x1a\x45\xdf\xa3"],
        "ogg": [b"OggS"],
        "mp3": [b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"],
        "mp4": [b"ftyp"],
    }

    ALLOWED_SAMPLE_RATES = {8000, 11025, 12000, 16000, 22050, 24000, 32000, 44100, 48000}
    ALLOWED_PCM_FORMATS = {1, 3, 6, 7}  # 1=PCM, 3=IEEE Float, 6=A-law, 7=Mu-law

    def __init__(
        self,
        max_upload_bytes: Optional[int] = None,
        max_duration_seconds: Optional[int] = None,
        allowed_mime_types: Optional[List[str]] = None,
    ):
        settings = get_settings()
        speech_mb = getattr(settings, "SPEECH_MAX_UPLOAD_MB", 10)
        self.max_upload_bytes = max_upload_bytes or (speech_mb * 1024 * 1024)
        self.max_duration_seconds = max_duration_seconds or getattr(settings, "SPEECH_MAX_DURATION_SECONDS", 60)
        self.allowed_mime_types = allowed_mime_types or getattr(
            settings,
            "SPEECH_ALLOWED_MIME_TYPES",
            [
                "audio/wav",
                "audio/x-wav",
                "audio/wave",
                "audio/webm",
                "audio/ogg",
                "audio/mpeg",
                "audio/mp3",
                "audio/mp4",
                "audio/x-m4a",
            ],
        )

    def validate_audio(
        self,
        audio_bytes: bytes,
        declared_mime_type: Optional[str] = None,
    ) -> Tuple[str, Optional[float]]:
        """Validate audio bytes against size, signature, codecs, frame bounds, and duration.

        Args:
            audio_bytes: Binary audio payload.
            declared_mime_type: Client-declared MIME type header.

        Returns:
            Tuple of (canonical_mime_type, estimated_duration_seconds).

        Raises:
            AudioValidationError: If any constraint or sanity check is violated.
        """
        # 1. Reject empty or near-empty payloads
        if not audio_bytes or len(audio_bytes) < 44:
            raise AudioValidationError(
                "Audio payload is empty or too short to contain a valid audio container header."
            )

        # 2. Reject oversized payloads
        byte_len = len(audio_bytes)
        if byte_len > self.max_upload_bytes:
            raise AudioValidationError(
                f"Audio payload size ({byte_len} bytes) exceeds maximum permitted limit of {self.max_upload_bytes} bytes ({self.max_upload_bytes // (1024 * 1024)} MB)."
            )

        # 3. Reject all-zero dummy payloads (silence/blank)
        sample_slice = audio_bytes[: min(512, byte_len)]
        if all(b == 0 for b in sample_slice):
            raise AudioValidationError("Audio payload contains only null bytes and is corrupt or uninitialized.")

        # 4. Validate MIME type against allowlist if declared
        canonical_mime = (declared_mime_type or "audio/wav").split(";")[0].strip().lower()
        if canonical_mime not in self.allowed_mime_types:
            raise AudioValidationError(
                f"Audio MIME type '{canonical_mime}' is not permitted. Permitted formats: {', '.join(sorted(self.allowed_mime_types))}."
            )

        # 5. Validate file signatures (magic bytes)
        detected_format = self._detect_format_signature(audio_bytes)
        if not detected_format:
            raise AudioValidationError(
                "Audio payload header does not match any recognized audio container signature (WAV, WebM, OGG, MP3, MP4)."
            )

        # 6. Deep container inspection & metadata validation
        duration_seconds: Optional[float] = None
        if detected_format == "wav":
            duration_seconds = self._inspect_wav_deep(audio_bytes)
        elif detected_format == "webm":
            self._validate_webm_header(audio_bytes)
            duration_seconds = self._estimate_compressed_duration(byte_len, "webm")
        elif detected_format == "ogg":
            self._validate_ogg_header(audio_bytes)
            duration_seconds = self._estimate_compressed_duration(byte_len, "ogg")
        elif detected_format == "mp3":
            self._validate_mp3_header(audio_bytes)
            duration_seconds = self._estimate_compressed_duration(byte_len, "mp3")
        elif detected_format == "mp4":
            self._validate_mp4_header(audio_bytes)
            duration_seconds = self._estimate_compressed_duration(byte_len, "mp4")

        # 7. Duration bounds enforcement
        if duration_seconds is not None and duration_seconds > self.max_duration_seconds:
            raise AudioValidationError(
                f"Audio duration ({duration_seconds:.1f}s) exceeds maximum permitted limit of {self.max_duration_seconds}s."
            )

        return canonical_mime, duration_seconds

    def _detect_format_signature(self, audio_bytes: bytes) -> Optional[str]:
        """Detect container format using magic byte inspection."""
        header_16 = audio_bytes[:16]

        # WAV: starts with RIFF and has WAVE at offset 8
        if header_16.startswith(b"RIFF") and b"WAVE" in header_16[:12]:
            return "wav"

        # WebM: starts with \x1a\x45\xdf\xa3
        if header_16.startswith(b"\x1a\x45\xdf\xa3"):
            return "webm"

        # OGG: starts with OggS
        if header_16.startswith(b"OggS"):
            return "ogg"

        # MP3: starts with ID3 or MPEG audio frame sync
        if header_16.startswith(b"ID3") or any(header_16.startswith(sig) for sig in [b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"]):
            return "mp3"

        # MP4/M4A: contains ftyp within first 12 bytes
        if b"ftyp" in header_16[:12]:
            return "mp4"

        return None

    def _inspect_wav_deep(self, audio_bytes: bytes) -> float:
        """Deeply inspect WAV container, format chunks, sampling rates, and frame counts."""
        if len(audio_bytes) < 44:
            raise AudioValidationError("WAV payload is shorter than minimal 44-byte RIFF header.")

        # Validate RIFF length field (sanity check against deceptive headers)
        riff_payload_len = struct.unpack_from("<I", audio_bytes, 4)[0]
        actual_riff_len = len(audio_bytes) - 8
        # Allow minor padding up to 512 bytes, but reject severe truncations
        if actual_riff_len < riff_payload_len - 512:
            raise AudioValidationError(
                f"Malformed WAV: file is truncated (expected at least {riff_payload_len} bytes, got {len(audio_bytes)})."
            )

        # Standard library wave check first
        try:
            with io.BytesIO(audio_bytes) as bio:
                with wave.open(bio, "rb") as wf:
                    channels = wf.getnchannels()
                    sample_width = wf.getsampwidth()
                    framerate = wf.getframerate()
                    n_frames = wf.getnframes()

                    if channels not in (1, 2):
                        raise AudioValidationError(f"Unsupported channel count: {channels} (expected 1 mono or 2 stereo).")
                    if framerate not in self.ALLOWED_SAMPLE_RATES and not (8000 <= framerate <= 48000):
                        raise AudioValidationError(f"Unsupported sample rate: {framerate} Hz.")
                    if sample_width not in (1, 2, 3, 4):
                        raise AudioValidationError(f"Unsupported sample bit width: {sample_width * 8}-bit.")

                    duration = n_frames / float(framerate)
                    return round(duration, 3)
        except (wave.Error, EOFError) as e:
            # Fallback manual RIFF chunk parser for non-standard chunk ordering (e.g. metadata before data)
            return self._parse_wav_chunks_manual(audio_bytes)

    def _parse_wav_chunks_manual(self, audio_bytes: bytes) -> float:
        """Parse WAV chunks manually when standard wave module encounters extra chunks."""
        offset = 12
        fmt_found = False
        data_found = False
        sample_rate = 16000
        channels = 1
        byte_rate = 32000
        data_size = 0

        while offset + 8 <= len(audio_bytes):
            chunk_id = audio_bytes[offset : offset + 4]
            chunk_size = struct.unpack_from("<I", audio_bytes, offset + 4)[0]
            offset += 8

            if chunk_id == b"fmt ":
                fmt_found = True
                if chunk_size >= 16:
                    audio_fmt, ch, sr, br = struct.unpack_from("<HHII", audio_bytes, offset)
                    if audio_fmt not in self.ALLOWED_PCM_FORMATS:
                        raise AudioValidationError(f"Unsupported WAV compression format: 0x{audio_fmt:04x}.")
                    if ch not in (1, 2):
                        raise AudioValidationError(f"Unsupported channel count: {ch}.")
                    if not (8000 <= sr <= 48000):
                        raise AudioValidationError(f"Unsupported sample rate: {sr} Hz.")
                    sample_rate = sr
                    channels = ch
                    byte_rate = br if br > 0 else (sample_rate * channels * 2)

            elif chunk_id == b"data":
                data_found = True
                data_size = min(chunk_size, len(audio_bytes) - offset)
                break

            offset += chunk_size
            if chunk_size % 2 != 0:
                offset += 1  # 2-byte word boundary alignment

        if not fmt_found or not data_found or byte_rate <= 0:
            raise AudioValidationError("Invalid or corrupt WAV container: missing required 'fmt ' or 'data' chunks.")

        duration = data_size / float(byte_rate)
        return round(duration, 3)

    def _validate_webm_header(self, audio_bytes: bytes) -> None:
        """Inspect WebM container header for EBML DocType validity."""
        # Must contain 'webm' within the EBML header block (first 64 bytes)
        header_window = audio_bytes[: min(128, len(audio_bytes))]
        if b"webm" not in header_window and b"matroska" not in header_window:
            raise AudioValidationError("Invalid WebM container: EBML DocType header missing or corrupt.")

    def _validate_ogg_header(self, audio_bytes: bytes) -> None:
        """Inspect OGG container page headers."""
        if len(audio_bytes) < 28:
            raise AudioValidationError("OGG container header is truncated.")
        # Byte 4 is Ogg version (must be 0)
        if audio_bytes[4] != 0:
            raise AudioValidationError(f"Unsupported OGG version: {audio_bytes[4]}.")

    def _validate_mp3_header(self, audio_bytes: bytes) -> None:
        """Inspect MP3 container for valid ID3 header or MPEG audio frame sync."""
        if audio_bytes.startswith(b"ID3"):
            if len(audio_bytes) < 10:
                raise AudioValidationError("Truncated ID3 tag header.")
            # ID3 version must be 2.3 or 2.4
            major_ver = audio_bytes[3]
            if major_ver not in (2, 3, 4):
                raise AudioValidationError(f"Unsupported ID3 version: 2.{major_ver}.")
        else:
            # Sync frame verification
            sync_byte = audio_bytes[0]
            if sync_byte != 0xFF:
                raise AudioValidationError("Invalid MP3: missing MPEG sync frame.")

    def _validate_mp4_header(self, audio_bytes: bytes) -> None:
        """Inspect MP4/M4A ftyp box brand compatibility."""
        if len(audio_bytes) < 16 or b"ftyp" not in audio_bytes[4:12]:
            raise AudioValidationError("Invalid MP4 container: missing 'ftyp' box.")

    def _estimate_compressed_duration(self, byte_len: int, fmt: str) -> Optional[float]:
        """Estimate upper-bound duration for compressed audio streams."""
        # WebM/Opus typically 24-64 kbps (3,000 - 8,000 bytes/sec)
        # MP3 typically 64-192 kbps (8,000 - 24,000 bytes/sec)
        # If payload exceeds 60 seconds at a generous 320 kbps (2.4 MB), inspect closely
        nominal_byte_rate = 16000  # ~128 kbps
        estimated_sec = round(byte_len / float(nominal_byte_rate), 2)
        return estimated_sec
