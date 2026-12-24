import { useState } from "react";
import { SignIn, SignUp } from "@clerk/react";

const clerkAppearance = {
  variables: {
    colorPrimary: "#6366f1",
    colorBackground: "#0f172a",
    colorText: "#f8fafc",
    colorTextSecondary: "#94a3b8",
    colorInputBackground: "#020617",
    colorInputText: "#f8fafc",
    borderRadius: "12px",
  },
};

export default function AuthScreen() {
  const [mode, setMode] = useState("sign-in");

  return (
    <main className="auth-shell">
      <section className="panel auth-hero">
        <div className="brand">
          <div className="logo">T</div>
          <div>
            <h3>Tracy</h3>
            <span>Incident Intelligence</span>
          </div>
        </div>

        <span className="eyebrow">Evidence-grounded RCA</span>
        <h1>Sign in to your private incident workspace</h1>
        <p>
          Upload logs, runbooks, and incident reports into isolated knowledge bases.
          Every retrieval query and root cause analysis stays scoped to your account.
        </p>

        <div className="auth-highlights">
          <div>
            <strong>Isolated knowledge bases</strong>
            <span>Each workspace belongs strictly to your authenticated user account.</span>
          </div>
          <div>
            <strong>Traceable evidence gate</strong>
            <span>Weak semantic retrieval triggers abstention instead of hallucinated diagnoses.</span>
          </div>
        </div>
      </section>

      <section className="panel auth-card">
        <div className="auth-tabs" role="tablist" aria-label="Authentication mode">
          <button
            type="button"
            role="tab"
            aria-selected={mode === "sign-in"}
            className={mode === "sign-in" ? "auth-tab active" : "auth-tab secondary-btn"}
            onClick={() => setMode("sign-in")}
          >
            Sign in
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === "sign-up"}
            className={mode === "sign-up" ? "auth-tab active" : "auth-tab secondary-btn"}
            onClick={() => setMode("sign-up")}
          >
            Create account
          </button>
        </div>

        <div className="auth-widget">
          {mode === "sign-in" ? (
            <SignIn
              routing="virtual"
              appearance={clerkAppearance}
              fallback={<div className="auth-loading-inline">Loading sign in...</div>}
            />
          ) : (
            <SignUp
              routing="virtual"
              appearance={clerkAppearance}
              fallback={<div className="auth-loading-inline">Loading sign up...</div>}
            />
          )}
        </div>
      </section>
    </main>
  );
}
