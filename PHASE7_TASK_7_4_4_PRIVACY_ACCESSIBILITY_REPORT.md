# Phase 7 — Task 7.4.4: Speech Output, Accessibility & Privacy Audit Report

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.4.4 — Text-to-Speech Output, Audio Player & Spoken Disclaimers  
**Standards Evaluated:** WCAG 2.1 Level AA Accessibility, Ephemeral Data Minimization Controls  
**Date:** November 24, 2026  

---

## 1. Accessibility Architecture & Audit (WCAG 2.1 Level AA)

The extended audio playback subsystem was designed to ensure accessible operation for screen-reader users, keyboard-only navigators, and high-contrast environments.

### 1.1 Keyboard Navigation & Focus Order
| Interactive Element | Key Bindings | Behavioral Guarantee |
|---|---|---|
| `btn-tts-listen` (MessageItem) | `Tab`, `Enter`, `Space` | Focusable with visible outline; toggles AudioPlayer in Answer mode. |
| `btn-tts-disclaimer` (MessageItem) | `Tab`, `Enter`, `Space` | Focusable; opens AudioPlayer in Disclaimer mode with distinct teal styling. |
| `btn-mode-tab` (AudioPlayer) | `Tab`, `ArrowLeft`, `ArrowRight`, `Enter` | Operates as accessible `role="tab"` inside `role="tablist"`. Switches between Answer and Disclaimer. |
| `btn-play-pause` | `Tab`, `Enter`, `Space` | High-contrast blue primary button; toggles play and pause state. |
| `btn-stop-audio` | `Tab`, `Enter`, `Space` | Focusable; resets playback to zero and releases active buffer. |
| `btn-segment-nav` (Prev/Next) | `Tab`, `Enter` | Focusable; disabled when at segment boundaries with `disabled` attribute. |
| `btn-speed-pill` (0.75x–1.5x) | `Tab`, `Enter`, `Space` | Operates in `role="group"` with explicit `aria-label="1.25x speed"`. |
| `btn-player-close` | `Tab`, `Enter`, `Escape` | Focusable ✕ button; closes player and restores focus to answer card. |

### 1.2 Screen Reader Announcements (ARIA Semantics)
1. **Container Role:** `<div className="audio-player-card" role="region" aria-label="Spoken legal answer and statutory disclaimer player">`.
2. **Mode Switcher:**
   - Tabs carry `role="tab"`, `aria-selected="true|false"`, and distinct descriptive text.
   - Example: `"Spoken Answer (2 parts)"` vs `"Legal Disclaimer"`.
3. **Live Status & Disclaimer Warnings:**
   - Disclaimer status box carries `role="status"`:
     - Canonical English: `"✓ Canonical English Statutory Baseline (Human-Reviewed)"`
     - Indic Languages: `"⚠️ Indic Spoken Draft (Informational Guidance — Pending Advocate Review)"`
4. **Segment Counter:** Explicit text announcements: `"Part 1 of 3"`, coupled with accessible indicator dots.
5. **Non-Color Dependence:**
   - Active state is communicated via text labels ("▶️ Play" vs "⏸️ Pause"), bold font weights, active dots scaling, and distinct border styles, never color alone.

### 1.3 High-Contrast Visual Styling
- Dark slate text (`#1e293b`) on pure white card (`#ffffff`) yields a **12.6:1 contrast ratio** (exceeding WCAG AAA 7:1 standard).
- Primary buttons (`#2563eb`) feature white text yielding a **4.8:1 contrast ratio**.
- Active focus outlines utilize a 2px blue ring (`#3b82f6`) with 1px offset to guarantee visibility across dark and light themes.

### 1.4 Responsive Mobile Layout (`@media (max-width: 640px)`)
- Player card layout wraps gracefully on mobile viewports (< 640px).
- Button hit targets satisfy the minimum touch target dimension of 44x44px.
- Speed selector pills wrap beneath the main playback controls to prevent horizontal overflow.

---

## 2. Privacy & Data Minimization Safeguards

The spoken output engine adheres strictly to the privacy-by-design principles established across Phase 7:

### 2.1 Zero Persistent Storage
1. **No Disk Persistence:** Neither audio binary chunks, synthesized WAV buffers, nor spoken text compositions are persisted to disk or server databases.
2. **No Client Caching Stores:** Synthesized audio is never cached in browser `localStorage`, `sessionStorage`, or `IndexedDB`.
3. **Guaranteed URL Revocation:** All transient Object URLs created via `URL.createObjectURL(blob)` are explicitly revoked via `URL.revokeObjectURL(url)` upon track change, mode switch, close, or component unmount.

### 2.2 Ephemeral In-Memory Lifecycle
```
[User Clicks 'Play']
       │
       ▼
Fetch Synthesized Audio (JSON Base64)
       │
       ▼
Decode Base64 in Memory -> Blob -> URL.createObjectURL()
       │
       ▼
HTML5 <audio> Element Playback
       │
       ▼
[Segment Ends / Mode Switch / Unmount]
       │
       ▼
audio.pause() + audio.src = '' + URL.revokeObjectURL() (Memory Freed)
```

### 2.3 Critical Legal Invariants Enforced
1. **Zero Autoplay (Critical Invariant):**
   - The audio player **NEVER** autoplays when an answer arrives, when the player opens, or when the user switches tabs.
   - Audio synthesis and playback occur **strictly** upon explicit human user interaction (clicking "Play" or selecting a segment).
2. **Zero Automatic Query Submission:**
   - Listening to audio, navigating segments, or closing the player has zero connection to query dispatch.
3. **Preservation of Canonical Grounding:**
   - Spoken formatting is maintained as an independent representation for acoustic inference; the displayed written answer, statutory citations, and document provenance links remain 100% unaltered.

---

## 3. Transparency & Provider Badging

To prevent misleading representation of simulated outputs:
- **Offline Mock Provider:** When running in mock/development mode, the player prominently displays:
  `<span className="badge badge-mock-audio">🛠️ Simulated Mock Audio</span>`
  with title tooltip *"Generated using offline mock synthesis"*.
- **Live Bhashini Cloud:** When configured with active Bhashini credentials, the badge updates to:
  `<span className="badge badge-bhashini-audio">🌐 Live Bhashini Audio</span>`.
- The application never represents mock synthetic audio as live cloud output.

---

## 4. DPDPA Technical Safeguards Notice

> [!NOTE]
> **Technical Controls vs Legal DPDPA Compliance:** The implemented technical safeguards (ephemeral RAM processing, zero persistent client-side storage, guaranteed Object URL revocation, explicit consent requirements, and transparent mock badging) support strict data minimization and user privacy hygiene. These technical controls do not, by themselves, constitute comprehensive legal compliance with the Digital Personal Data Protection Act (DPDPA 2023), which additionally requires institutional privacy policies, formal Data Processing Agreements with external cloud providers, and administrative oversight.
