import React, { useRef, useEffect, useState } from 'react';

/**
 * Lightweight Audio Waveform Visualizer (Task 7.5.2)
 *
 * Captures real-time audio amplitude from the active microphone MediaStream using
 * an AnalyserNode and renders animated bars on a canvas.
 * - Local-only processing in browser memory.
 * - No persistent audio buffering or recording storage.
 * - Cleans up AudioContext, AnalyserNode, and MediaStreamSource on stop or unmount.
 * - Gracefully falls back to a CSS pulsating indicator if Web Audio API is unavailable.
 */
export default function WaveformVisualizer({
  stream = null,
  isRecording = false,
  width = 240,
  height = 36,
  barColor = '#0284c7', // Tailwind sky-600 / teal
  className = '',
}) {
  const canvasRef = useRef(null);
  const audioContextRef = useRef(null);
  const analyserRef = useRef(null);
  const sourceRef = useRef(null);
  const animationFrameRef = useRef(null);

  const hasAudioContext = typeof window !== 'undefined' && Boolean(window.AudioContext || window.webkitAudioContext);
  const [useFallback, setUseFallback] = useState(!hasAudioContext);

  useEffect(() => {
    // Check Web Audio API availability
    const AudioContextClass = typeof window !== 'undefined'
      ? (window.AudioContext || window.webkitAudioContext)
      : null;

    if (!AudioContextClass || !stream || !isRecording) {
      return;
    }

    let isCancelled = false;

    try {
      const ctx = new AudioContextClass();
      audioContextRef.current = ctx;

      const analyser = ctx.createAnalyser();
      analyser.fftSize = 64;
      analyser.smoothingTimeConstant = 0.8;
      analyserRef.current = analyser;

      const source = ctx.createMediaStreamSource(stream);
      source.connect(analyser);
      sourceRef.current = source;

      const bufferLength = analyser.frequencyBinCount;
      const dataArray = new Uint8Array(bufferLength);
      const canvas = canvasRef.current;
      if (!canvas) return;
      const canvasCtx = canvas.getContext('2d');

      const draw = () => {
        if (isCancelled || !isRecording) return;
        animationFrameRef.current = requestAnimationFrame(draw);

        analyser.getByteFrequencyData(dataArray);

        if (canvasCtx && canvas) {
          canvasCtx.clearRect(0, 0, canvas.width, canvas.height);

          const barCount = 18;
          const barWidth = (canvas.width / barCount) - 2;
          let x = 1;

          for (let i = 0; i < barCount; i++) {
            // Map bar index to frequency bin
            const binIndex = Math.min(Math.floor((i / barCount) * bufferLength), bufferLength - 1);
            const value = dataArray[binIndex] || 0;
            // Scale height with a minimum resting height of 3px
            const barHeight = Math.max(3, (value / 255) * canvas.height * 0.9);

            const y = (canvas.height - barHeight) / 2;

            canvasCtx.fillStyle = barColor;
            canvasCtx.beginPath();
            if (canvasCtx.roundRect) {
              canvasCtx.roundRect(x, y, barWidth, barHeight, 2);
            } else {
              canvasCtx.rect(x, y, barWidth, barHeight);
            }
            canvasCtx.fill();

            x += barWidth + 2;
          }
        }
      };

      draw();
    } catch (err) {
      console.warn('Web Audio API visualization unavailable, using fallback:', err);
      setUseFallback(true);
    }

    return () => {
      isCancelled = true;
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
        animationFrameRef.current = null;
      }
      if (sourceRef.current) {
        try {
          sourceRef.current.disconnect();
        } catch {}
        sourceRef.current = null;
      }
      if (analyserRef.current) {
        try {
          analyserRef.current.disconnect();
        } catch {}
        analyserRef.current = null;
      }
      if (audioContextRef.current && audioContextRef.current.state !== 'closed') {
        audioContextRef.current.close().catch(() => {});
        audioContextRef.current = null;
      }
    };
  }, [stream, isRecording, barColor]);

  if (!isRecording) {
    return null;
  }

  if (useFallback) {
    return (
      <div
        className={`waveform-fallback-container ${className}`}
        role="presentation"
        aria-label="Audio recording in progress"
      >
        <span className="waveform-bar bar-pulse-1" />
        <span className="waveform-bar bar-pulse-2" />
        <span className="waveform-bar bar-pulse-3" />
        <span className="waveform-bar bar-pulse-4" />
        <span className="waveform-bar bar-pulse-5" />
        <span className="waveform-bar bar-pulse-4" />
        <span className="waveform-bar bar-pulse-2" />
        <span className="waveform-bar bar-pulse-1" />
      </div>
    );
  }

  return (
    <div className={`waveform-visualizer-container ${className}`} role="presentation" aria-hidden="true">
      <canvas
        ref={canvasRef}
        width={width}
        height={height}
        className="waveform-canvas"
      />
    </div>
  );
}
