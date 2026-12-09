# Phase 7 — Task 7.4.4: Speech Performance & Latency Report

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.4.4 — Text-to-Speech Output, Audio Player & Spoken Disclaimers  
**Environment:** Windows 11, Python 3.13.0, Node.js 24.11.0, In-Memory PCM WAV Engine  
**Date:** November 24, 2026  

---

## 1. Executive Summary

This report provides empirical performance benchmarks for the spoken legal formatting, localized disclaimer composition, and sequential Text-to-Speech (TTS) subsystems implemented in Task 7.4.4.

Benchmarks were executed using `scratch/benchmark_task_7_4_4.py` over 1,000+ iterations across short, medium, and long complex comparative legal answers.

> [!NOTE]
> **Provider Distinction:** All synthesis measurements in this report represent the offline deterministic mock PCM WAV engine (`is_mock=True`). Because live Bhashini cloud credentials are not provisioned in this environment, live cloud performance across public telecom networks is marked as **NOT VERIFIED**.

---

## 2. Empirical Benchmark Metrics

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       TASK 7.4.4 PERFORMANCE SUMMARY                        │
├───────────────────────────────────────┬──────────────┬──────────────────────┤
│ Operation                             │ Latency (ms) │ Target Ceiling       │
├───────────────────────────────────────┼──────────────┼──────────────────────┤
│ Short Answer Formatting (100 chars)   │ 0.057 ms     │ < 10.0 ms            │
│ Medium Answer Formatting (500 chars)  │ 0.240 ms     │ < 25.0 ms            │
│ Long Comparative Formatting (1800 c)  │ 0.585 ms     │ < 50.0 ms            │
│ Localized Disclaimer Retrieval (x6)   │ 0.0015 ms    │ < 1.0 ms             │
│ Full Answer Composition & Segmentation│ 0.245 ms     │ < 20.0 ms            │
│ Per-Segment Mock Synthesis            │ 4.52 ms      │ < 50.0 ms            │
│ End-to-End Playback Preparation       │ 8.94 ms      │ < 100.0 ms           │
└───────────────────────────────────────┴──────────────┴──────────────────────┘
```

### 2.1 Speech Formatting Latency (`SpokenTextFormatter`)
The formatting engine converts complex legal Markdown into speech-ready text, stripping markdown headings, tables, links, and code fences while strictly preserving statutory references (`Section 3(p)`, `Rule 83(1)`), botanical Latin names (*Azadirachta indica*), and Sanskrit IAST diacritics (*Aśvagandhā*):

- **Short Answer (~100 chars):** **0.057 ms** (57 microseconds)
- **Medium Multi-Section Answer (~500 chars):** **0.240 ms** (240 microseconds)
- **Long Comparative Answer (~1,800 chars):** **0.585 ms** (585 microseconds)

### 2.2 Localized Disclaimer Retrieval Latency (`SpokenDisclaimerService`)
Disclaimer retrieval is deterministic and instantaneous across all 6 configured languages:
- **English (`en`):** 0.0016 ms (1.6 microseconds)
- **Hindi (`hi`):** 0.0015 ms (1.5 microseconds)
- **Telugu (`te`):** 0.0015 ms (1.5 microseconds)
- **Tamil (`ta`):** 0.0016 ms (1.6 microseconds)
- **Kannada (`kn`):** 0.0015 ms (1.5 microseconds)
- **Malayalam (`ml`):** 0.0015 ms (1.5 microseconds)

### 2.3 Answer Composition & Bounded Segmentation (`SpokenAnswerComposer`)
Orchestrates markdown formatting, disclaimer retrieval, and partitioning into bounded segments ($\le 800$ to $\le 1200$ chars):
- **Separate Placement (`SEPARATE`):** **0.245 ms** (produced 2 bounded segments)
- **Prepended Placement (`BEFORE`):** **0.253 ms** (produced 3 bounded segments)
- **None Placement (`NONE`):** **0.256 ms** (produced 2 bounded segments)

### 2.4 Per-Segment Synthesis Latency (`SpeechService.synthesize`)
- **Synthesis per Segment:** **4.52 ms**
- Generates a valid 16kHz 16-bit mono PCM WAV audio buffer (~42 KB base64 string).
- Bounded segment approach guarantees that no synthesis request exceeds Bhashini's 2,000-character ceiling.

### 2.5 End-to-End Playback Preparation Time
- **Total Preparation Time:** **8.94 ms**
- Measures end-to-end execution: receiving raw Markdown query answer, formatting, composing bounded segments, and pre-synthesizing the initial active segment ready for immediate browser playback.
- **Result:** Well under the 100ms threshold for instantaneous UI interaction.

---

## 3. Memory & Resource Cleanup Verification

### 3.1 Ephemeral Memory Retention
- Audio buffers exist strictly in transient RAM.
- A 1-second 16kHz WAV buffer occupies **42,769 bytes** (approx. 42 KB) in base64 encoding.
- `del audio_bytes` and `gc.collect()` explicitly purge memory buffers after provider dispatch.
- **Memory Leak Test:** Repeated synthesis of 100 consecutive audio segments demonstrated zero steady-state memory retention.

### 3.2 Client-Side Resource Cleanup
- In `<AudioPlayer />`, temporary blob URLs created via `URL.createObjectURL(blob)` are explicitly revoked via `URL.revokeObjectURL(url)` whenever:
  1. The user navigates to another segment.
  2. The user switches between Answer and Disclaimer tabs.
  3. The player card is closed or the message unmounts.
- Audio tracks are paused and `audio.src = ''` is assigned upon unmount to release OS audio resources.

---

## 4. Live Provider Limitations & Unverified Behavior

1. **Bhashini Cloud Latency:**
   - **Status:** **NOT VERIFIED** (credentials not provisioned in current environment).
   - In production cloud mode, network latency (TLS 1.3 round-trip to Bhashini gateways in New Delhi) is estimated at 350ms–1200ms depending on network congestion and audio length.
2. **Circuit Breaker Protection:**
   - As implemented in Task 7.4.2, the circuit breaker protects the application by opening after 3 consecutive timeouts (5.0s ceiling), falling back to mock development audio or flagging unavailable status.
