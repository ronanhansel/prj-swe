"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import { useToast } from "@/components/Toast";
import { Icon } from "@/components/Icon";
import { Ring, Stat, Skeleton, Empty, Badge } from "@/components/UI";
import type { Quiz, QuizResult } from "@/lib/types";

export default function StudentQuizPage() {
  const { cid } = useParams<{ cid: string }>();
  const router = useRouter();
  const toast = useToast();

  const [quiz, setQuiz] = useState<Quiz | null | undefined>(undefined);
  const [answers, setAnswers] = useState<Record<string, number | string>>({});
  const [result, setResult] = useState<QuizResult | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get<Quiz | null>(`/chapters/${cid}/quiz`).then(setQuiz).catch(() => setQuiz(null));
  }, [cid]);

  async function submit() {
    if (!quiz) return;
    setBusy(true);
    try {
      const r = await api.post<QuizResult>(`/quizzes/${quiz.id}/submit`, { answers });
      setResult(r);
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Could not submit quiz.", "bad");
    } finally {
      setBusy(false);
    }
  }

  function retake() {
    setResult(null);
    setAnswers({});
  }

  if (quiz === undefined) {
    return <div className="page"><Skeleton w="40%" h={32} /><div style={{ height: 24 }} /><Skeleton h={160} /></div>;
  }
  if (quiz === null) {
    return (
      <div className="page">
        <div className="card"><Empty title="No quiz here" hint="This chapter doesn’t have a quiz yet." action={
          <button className="btn btn-ghost btn-sm" onClick={() => router.back()}><Icon name="back" size={15} /> Back</button>
        } /></div>
      </div>
    );
  }

  return (
    <div className="page" style={{ maxWidth: 760 }}>
      <button className="ghosted" style={{ marginBottom: 12 }} onClick={() => router.back()}>
        <Icon name="back" size={16} /> Back to lecture
      </button>
      <div className="phead">
        <div>
          <div className="eyebrow">Quiz</div>
          <h1>{quiz.title}</h1>
          <p className="sub">{quiz.questions.length} questions · multiple-choice is graded instantly.</p>
        </div>
      </div>

      {result ? (
        <div className="col" style={{ gap: 18 }}>
          <div className="card card-pad row" style={{ gap: 22, alignItems: "center" }}>
            <Ring value={result.total ? (result.correct / result.total) * 100 : 0} size={92}
              label={`${Math.round(result.score)}%`} />
            <div className="row" style={{ gap: 28 }}>
              <Stat value={`${result.correct}/${result.total}`} label="Correct" />
              {result.pending_review > 0 && <Stat value={result.pending_review} label="Awaiting review" />}
            </div>
            <button className="btn btn-primary" style={{ marginLeft: "auto" }} onClick={retake}>
              <Icon name="refresh" size={16} /> Retake
            </button>
          </div>

          {quiz.questions.map((q, i) => {
            const pq = result.per_question.find((p) => p.id === q.id);
            return (
              <div key={q.id} className="card card-pad col" style={{ gap: 10 }}>
                <div className="row between">
                  <span className="kicker">Question {i + 1}</span>
                  {pq?.pending ? <Badge tone="pending">awaiting review</Badge>
                    : pq?.correct ? <Badge tone="approved" pip>correct</Badge>
                    : <Badge tone="bad" pip>incorrect</Badge>}
                </div>
                <p style={{ fontWeight: 600 }}>{q.text}</p>
                {q.type === "mc" && (
                  <div className="col" style={{ gap: 6 }}>
                    {q.options.map((opt, oi) => {
                      const isCorrect = pq?.correct_index === oi;
                      const isChosen = pq?.chosen === oi;
                      return (
                        <div key={oi} className={`opt-result ${isCorrect ? "ok" : isChosen ? "no" : ""}`}>
                          {isCorrect ? <Icon name="check" size={15} /> : isChosen ? <Icon name="x" size={15} /> : <span style={{ width: 15 }} />}
                          <span>{opt}</span>
                        </div>
                      );
                    })}
                  </div>
                )}
                {q.type !== "mc" && (
                  <p className="muted" style={{ fontSize: 13 }}>Your response was recorded for your lecturer to review.</p>
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <div className="col" style={{ gap: 18 }}>
          {quiz.questions.map((q, i) => (
            <div key={q.id} className="card card-pad col" style={{ gap: 12 }}>
              <span className="kicker">Question {i + 1}</span>
              <p style={{ fontWeight: 600, fontSize: 15 }}>{q.text}</p>
              {q.type === "mc" ? (
                <div className="col" style={{ gap: 8 }}>
                  {q.options.map((opt, oi) => (
                    <label key={oi} className={`opt ${answers[q.id] === oi ? "on" : ""}`}>
                      <input type="radio" name={`q-${q.id}`} checked={answers[q.id] === oi}
                        onChange={() => setAnswers((a) => ({ ...a, [q.id]: oi }))} />
                      <span>{opt}</span>
                    </label>
                  ))}
                </div>
              ) : q.type === "text" ? (
                <textarea className="textarea" placeholder="Type your answer…"
                  value={(answers[q.id] as string) ?? ""}
                  onChange={(e) => setAnswers((a) => ({ ...a, [q.id]: e.target.value }))} />
              ) : (
                <input type="file" className="input"
                  onChange={(e) => setAnswers((a) => ({ ...a, [q.id]: e.target.files?.[0]?.name ?? "" }))} />
              )}
            </div>
          ))}
          <button className="btn btn-primary btn-lg" style={{ alignSelf: "flex-start" }} onClick={submit} disabled={busy}>
            {busy ? "Submitting…" : "Submit quiz"}
          </button>
        </div>
      )}
    </div>
  );
}
