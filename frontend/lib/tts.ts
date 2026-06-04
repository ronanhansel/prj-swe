// Browser Text-to-Speech narration via the Web Speech API (SpeechSynthesis).
// No external TTS provider: the lecture narration is spoken locally by the
// browser, with word-boundary callbacks driving the caption + avatar animation.

export interface SpeakOptions {
  lang?: string; // e.g. "en-US"
  rate?: number; // 0.5 - 2.0
  onBoundary?: (charIndex: number) => void;
  onEnd?: () => void;
  onStart?: () => void;
}

export function ttsSupported(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

/** Pick the closest available voice for a BCP-47 language tag. */
function pickVoice(lang: string): SpeechSynthesisVoice | undefined {
  const voices = window.speechSynthesis.getVoices();
  if (!voices.length) return undefined;
  const exact = voices.find((v) => v.lang === lang);
  if (exact) return exact;
  const base = lang.split("-")[0];
  return voices.find((v) => v.lang.startsWith(base)) ?? voices[0];
}

let current: SpeechSynthesisUtterance | null = null;

export function speak(text: string, opts: SpeakOptions = {}): void {
  if (!ttsSupported() || !text.trim()) {
    // no speech engine: fire onEnd after an estimated reading delay so the
    // lecture still advances gracefully (slides-only fallback)
    const ms = Math.min(12000, Math.max(2500, text.length * 45));
    opts.onStart?.();
    window.setTimeout(() => opts.onEnd?.(), ms);
    return;
  }
  cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = opts.lang ?? "en-US";
  u.rate = opts.rate ?? 1.0;
  const voice = pickVoice(u.lang);
  if (voice) u.voice = voice;

  if (opts.onBoundary) {
    u.onboundary = (e) => opts.onBoundary?.(e.charIndex);
  }
  u.onstart = () => opts.onStart?.();
  u.onend = () => {
    if (current === u) current = null;
    opts.onEnd?.();
  };
  current = u;
  window.speechSynthesis.speak(u);
}

export function pause(): void {
  if (ttsSupported() && window.speechSynthesis.speaking) {
    window.speechSynthesis.pause();
  }
}

export function resume(): void {
  if (ttsSupported() && window.speechSynthesis.paused) {
    window.speechSynthesis.resume();
  }
}

export function cancel(): void {
  if (ttsSupported()) {
    window.speechSynthesis.cancel();
  }
  current = null;
}

/** Voices load asynchronously in some browsers; warm them up early. */
export function warmVoices(): void {
  if (ttsSupported()) {
    window.speechSynthesis.getVoices();
    window.speechSynthesis.onvoiceschanged = () => {
      window.speechSynthesis.getVoices();
    };
  }
}

/** List installed voices (sorted by language). Empty if unsupported/not loaded. */
export function listVoices(): SpeechSynthesisVoice[] {
  if (!ttsSupported()) return [];
  return [...window.speechSynthesis.getVoices()].sort((a, b) =>
    a.lang.localeCompare(b.lang) || a.name.localeCompare(b.name)
  );
}

/** Speak a short sample so the teacher can preview voice + rate. */
export function previewVoice(lang: string, rate: number): void {
  speak("Hello — this is how your AI lecturer will sound.", { lang, rate });
}
