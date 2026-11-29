import { useCallback, useRef, useState } from "react";

/** Live microphone level (0..1) via Web Audio AnalyserNode. Also exposes the stream for MediaRecorder. */
export function useVolume() {
  const [level, setLevel] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const ctxRef = useRef<AudioContext | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const rafRef = useRef<number>(0);
  const peakRef = useRef(0);

  const start = useCallback(async (): Promise<MediaStream | null> => {
    peakRef.current = 0;
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw new Error("insecure");
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      streamRef.current = stream;
      const Ctx = window.AudioContext || (window as any).webkitAudioContext;
      const ctx: AudioContext = new Ctx();
      ctxRef.current = ctx;
      const src = ctx.createMediaStreamSource(stream);
      const an = ctx.createAnalyser();
      an.fftSize = 1024;
      src.connect(an);
      const buf = new Float32Array(an.fftSize);
      const tick = () => {
        an.getFloatTimeDomainData(buf);
        let sum = 0;
        for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
        const rms = Math.sqrt(sum / buf.length);
        const lvl = Math.min(1, rms * 6);
        peakRef.current = Math.max(peakRef.current, lvl);
        setLevel(lvl);
        rafRef.current = requestAnimationFrame(tick);
      };
      tick();
      setError(null);
      return stream;
    } catch (e) {
      setError("mic");
      return null;
    }
  }, []);

  const stop = useCallback(() => {
    cancelAnimationFrame(rafRef.current);
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    ctxRef.current?.close().catch(() => {});
    ctxRef.current = null;
    setLevel(0);
    return peakRef.current;
  }, []);

  return { level, error, start, stop, peak: () => peakRef.current, stream: () => streamRef.current };
}
