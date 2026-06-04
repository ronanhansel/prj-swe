"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useToast } from "@/components/Toast";
import { Icon } from "@/components/Icon";
import { Lumen } from "@/components/Lumen";
import { listVoices, previewVoice, warmVoices, ttsSupported } from "@/lib/tts";
import type { AvatarConfig, CourseDetail } from "@/lib/types";

export function AvatarConfigCard({
  courseId,
  avatar,
  onSaved,
}: {
  courseId: number;
  avatar: AvatarConfig;
  onSaved: (course: CourseDetail) => void;
}) {
  const toast = useToast();
  const [name, setName] = useState(avatar.avatar_name);
  const [lang, setLang] = useState(avatar.voice_language);
  const [rate, setRate] = useState(avatar.speech_rate);
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    warmVoices();
    const update = () => setVoices(listVoices());
    update();
    if (ttsSupported()) {
      window.speechSynthesis.onvoiceschanged = update;
    }
  }, []);

  // unique BCP-47 languages from installed voices
  const langs = Array.from(new Set(voices.map((v) => v.lang))).sort();

  async function save() {
    setBusy(true);
    try {
      const updated = await api.put<CourseDetail>(`/courses/${courseId}/avatar`, {
        avatar_name: name.trim() || "Lumen",
        voice_language: lang,
        voice_accent: lang.split("-")[1] ?? "",
        speech_rate: rate,
      });
      onSaved(updated);
      toast("Avatar saved", "good");
    } catch {
      toast("Could not save avatar.", "bad");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card card-pad col" style={{ gap: 16 }}>
      <div className="row between">
        <h2 className="display" style={{ fontSize: 20, fontWeight: 500 }}>
          AI Lecturer
        </h2>
        <Icon name="settings" size={18} style={{ color: "var(--ink-3)" }} />
      </div>

      <div className="row" style={{ gap: 16, alignItems: "center" }}>
        <Lumen size={72} state="speaking" />
        <div className="col" style={{ gap: 3 }}>
          <span style={{ fontWeight: 600, fontSize: 15 }}>{name || "Lumen"}</span>
          <span className="mono" style={{ fontSize: 11, color: "var(--ink-3)" }}>
            {lang} · {rate.toFixed(2)}×
          </span>
        </div>
      </div>

      <div className="field" style={{ marginBottom: 0 }}>
        <label>Avatar name</label>
        <input className="input" value={name} onChange={(e) => setName(e.target.value)} />
      </div>

      <div className="field" style={{ marginBottom: 0 }}>
        <label>Voice language</label>
        {langs.length > 0 ? (
          <select className="select" value={lang} onChange={(e) => setLang(e.target.value)}>
            {!langs.includes(lang) && <option value={lang}>{lang}</option>}
            {langs.map((l) => (
              <option key={l} value={l}>
                {l}
              </option>
            ))}
          </select>
        ) : (
          <input className="input" value={lang} onChange={(e) => setLang(e.target.value)} placeholder="en-US" />
        )}
        {!ttsSupported() && (
          <span className="hint">Browser voices unavailable here; narration falls back to timed captions.</span>
        )}
      </div>

      <div className="field" style={{ marginBottom: 0 }}>
        <label>
          Speech rate · <span className="mono">{rate.toFixed(2)}×</span>
        </label>
        <input
          type="range"
          min={0.5}
          max={1.6}
          step={0.05}
          value={rate}
          onChange={(e) => setRate(Number(e.target.value))}
          style={{ accentColor: "var(--accent)" }}
        />
      </div>

      <div className="row" style={{ gap: 10 }}>
        <button className="btn btn-ghost btn-sm" onClick={() => previewVoice(lang, rate)} disabled={!ttsSupported()}>
          <Icon name="play" size={14} /> Preview
        </button>
        <button className="btn btn-primary btn-sm" onClick={save} disabled={busy}>
          {busy ? "Saving…" : "Save avatar"}
        </button>
      </div>
    </div>
  );
}
