"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { useAuth, homeFor } from "@/components/Auth";
import { AuthAside } from "@/components/AuthAside";
import { ApiError } from "@/lib/api";

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const user = await login(email.trim(), password);
      router.replace(homeFor(user.role));
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Could not sign in. Try again."
      );
      setBusy(false);
    }
  }

  return (
    <div className="auth">
      <AuthAside />
      <div className="auth-main">
        <div className="auth-card fin">
          <h1>Welcome back</h1>
          <p className="sub">Sign in to continue to your courses.</p>

          {error && <div className="auth-err">{error}</div>}

          <form onSubmit={onSubmit}>
            <div className="field">
              <label htmlFor="email">Email</label>
              <input
                id="email"
                className="input"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@hust.edu.vn"
                required
              />
            </div>
            <div className="field">
              <label htmlFor="password">Password</label>
              <input
                id="password"
                className="input"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                required
              />
            </div>
            <button
              className="btn btn-primary btn-lg"
              style={{ width: "100%", justifyContent: "center" }}
              disabled={busy}
            >
              {busy ? "Signing in…" : "Sign in"}
            </button>
          </form>

          <div className="auth-switch">
            New here?{" "}
            <button onClick={() => router.push("/register")}>
              Create an account
            </button>
          </div>

          <div className="demo-hint">
            <strong>Demo accounts</strong>
            <br />
            Teacher · <span className="mono">linh.pham@hust.edu.vn</span> /{" "}
            <span className="mono">Teach123</span>
            <br />
            Student · <span className="mono">an.nguyen@sis.hust.edu.vn</span> /{" "}
            <span className="mono">Learn123</span>
          </div>
        </div>
      </div>
    </div>
  );
}
