// Browser Text-to-Speech narration via the Web Speech API (SpeechSynthesis).
// No external TTS provider: the lecture narration is spoken locally by the
// browser, with word-boundary callbacks driving the caption + avatar animation.

import { api, getToken } from "@/lib/api";

export interface SpeakOptions {
  lang?: string; // e.g. "en-US"
  rate?: number; // 0.5 - 2.0
  onBoundary?: (charIndex: number) => void;
  onEnd?: () => void;
  onStart?: () => void;
}

// "browser" = Web Speech API; "groq" = server-side Orpheus audio via /learn/tts.
let provider: "browser" | "groq" = "browser";
let audio: HTMLAudioElement | null = null;
let epoch = 0; // invalidates in-flight Groq fetches on cancel/new speak

export function configureTTS(p: "browser" | "groq"): void {
  provider = p;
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
  cancel();
  if (provider === "groq" && text.trim()) {
    speakGroq(text, opts);
    return;
  }
  speakBrowser(text, opts);
}

function speakGroq(text: string, opts: SpeakOptions): void {
  const mine = ++epoch;
  opts.onStart?.();
  const token = getToken();
  fetch(`${api.base}/learn/tts`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: JSON.stringify({ text: text.slice(0, 1500) }),
  })
    .then(async (r) => {
      if (!r.ok) throw new Error("tts");
      const url = URL.createObjectURL(await r.blob());
      if (mine !== epoch) return URL.revokeObjectURL(url); // cancelled while fetching
      const a = new Audio(url);
      audio = a;
      a.ontimeupdate = () => {
        if (a.duration && opts.onBoundary) opts.onBoundary(Math.floor((a.currentTime / a.duration) * text.length));
      };
      a.onended = () => {
        URL.revokeObjectURL(url);
        if (audio === a) audio = null;
        opts.onEnd?.();
      };
      void a.play();
    })
    .catch(() => {
      if (mine === epoch) speakBrowser(text, opts); // graceful fallback to browser voice
    });
}

function speakBrowser(text: string, opts: SpeakOptions = {}): void {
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
  if (audio) {
    audio.pause();
    return;
  }
  if (ttsSupported() && window.speechSynthesis.speaking) {
    window.speechSynthesis.pause();
  }
}

export function resume(): void {
  if (audio) {
    void audio.play();
    return;
  }
  if (ttsSupported() && window.speechSynthesis.paused) {
    window.speechSynthesis.resume();
  }
}

export function cancel(): void {
  epoch++;
  if (audio) {
    audio.pause();
    audio = null;
  }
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
