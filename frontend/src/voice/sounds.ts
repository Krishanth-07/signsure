// Tiny Web Audio sound effects (no audio files needed).
let ctx: AudioContext | null = null;

function tone(freqs: number[], dur = 0.18, type: OscillatorType = "sine", gain = 0.25) {
  try {
    const Ctx = window.AudioContext || (window as any).webkitAudioContext;
    ctx = ctx || new Ctx();
    const c = ctx!;
    let t = c.currentTime;
    for (const f of freqs) {
      const o = c.createOscillator();
      const g = c.createGain();
      o.type = type;
      o.frequency.value = f;
      g.gain.setValueAtTime(gain, t);
      g.gain.exponentialRampToValueAtTime(0.001, t + dur);
      o.connect(g).connect(c.destination);
      o.start(t);
      o.stop(t + dur);
      t += dur * 0.9;
    }
    return new Promise<void>((r) => setTimeout(r, freqs.length * dur * 900));
  } catch {
    return Promise.resolve();
  }
}

export const warnSound = () => tone([520, 360, 520, 360], 0.16, "square", 0.12);
export const okSound = () => tone([660, 880], 0.14, "sine", 0.25);
