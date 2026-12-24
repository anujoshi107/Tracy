import { useState } from "react";
import { SignIn, SignUp } from "@clerk/react";
import { TracyIcon } from "./TracyLogo";

const clerkAppearance = {
  variables: {
    colorPrimary: "#D9AD56",
    colorPrimaryForeground: "#0A0803",
    colorBackground: "#0B0B0A",
    colorForeground: "#F7F7F5",
    colorMuted: "#121210",
    colorMutedForeground: "#9B9B96",
    colorInput: "#050505",
    colorInputForeground: "#F7F7F5",
    colorNeutral: "#9B9B96",
    colorBorder: "rgba(217, 173, 86, 0.2)",
    colorRing: "rgba(217, 173, 86, 0.35)",
    colorDanger: "#F43F5E",
    colorSuccess: "#10B981",
    colorWarning: "#F59E0B",
    fontFamily:
      '"Inter", ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
    borderRadius: "12px",
  },
  elements: {
    rootBox: {
      width: "100%",
    },
    cardBox: {
      width: "100%",
      boxShadow: "0 24px 64px rgba(0, 0, 0, 0.78), 0 0 0 1px rgba(217, 173, 86, 0.18)",
      border: "1px solid rgba(217, 173, 86, 0.18)",
      borderRadius: "16px",
      backgroundColor: "#0B0B0A",
    },
    card: {
      backgroundColor: "#0B0B0A",
      boxShadow: "none",
      padding: "28px 26px 22px",
    },
    headerTitle: {
      color: "#F7F7F5",
      fontWeight: "700",
      fontSize: "22px",
      letterSpacing: "-0.02em",
    },
    headerSubtitle: {
      color: "#9B9B96",
      fontSize: "13.5px",
    },
    socialButtonsBlockButton: {
      backgroundColor: "#121210",
      border: "1px solid rgba(217, 173, 86, 0.2)",
      color: "#F7F7F5",
      boxShadow: "none",
    },
    socialButtonsBlockButtonText: {
      color: "#F7F7F5",
      fontWeight: "500",
    },
    dividerLine: {
      backgroundColor: "rgba(255, 255, 255, 0.08)",
    },
    dividerText: {
      color: "#9B9B96",
      fontSize: "12px",
    },
    formFieldLabel: {
      color: "#E2E0DA",
      fontSize: "12px",
      fontWeight: "600",
      letterSpacing: "0.02em",
    },
    formFieldInput: {
      backgroundColor: "#050505",
      borderColor: "rgba(255, 255, 255, 0.12)",
      color: "#F7F7F5",
      fontSize: "14px",
    },
    formFieldInputShowPasswordButton: {
      color: "#9B9B96",
    },
    formButtonPrimary: {
      background: "linear-gradient(180deg, #E4B960 0%, #C8983B 100%)",
      color: "#0A0803",
      fontWeight: "700",
      fontSize: "14px",
      boxShadow: "0 8px 24px rgba(217, 173, 86, 0.22)",
      border: "1px solid rgba(243, 211, 130, 0.35)",
    },
    footer: {
      backgroundColor: "#070707",
      borderTop: "1px solid rgba(255, 255, 255, 0.06)",
    },
    footerAction: {
      display: "none",
    },
    footerActionText: {
      color: "#A19C91",
    },
    footerActionLink: {
      color: "#F3D382",
      fontWeight: "600",
    },
    formFieldErrorText: {
      color: "#FDA4AF",
    },
    alertText: {
      color: "#FDA4AF",
    },
    identityPreviewText: {
      color: "#F5F3EE",
    },
    identityPreviewEditButton: {
      color: "#F3D382",
    },
    formResendCodeLink: {
      color: "#F3D382",
    },
  },
};

export default function AuthScreen() {
  const [mode, setMode] = useState("sign-in");

  return (
    <main className="auth-page">
      <header className="auth-topbar">
        <div className="tracy-brand">
          <TracyIcon size={34} />
          <span className="tracy-brand-name">Tracy</span>
        </div>
      </header>

      <section className="auth-grid" aria-label="Authentication">
        <div className="auth-hero-copy">
          <h1>
            Resolve incidents with clarity.
            <br />
            Powered by{" "}
            <span className="auth-wordmark-accent">Tracy.</span>
          </h1>
          <p>
            Trace operational evidence across production logs, runbooks, and
            post-mortems before forming a root cause hypothesis—isolated inside
            your workspace.
          </p>
        </div>

        <div className="auth-card-column">
          <div className="auth-clerk-slot">
            {mode === "sign-in" ? (
              <SignIn
                routing="virtual"
                appearance={clerkAppearance}
                fallback={
                  <div className="auth-loading-inline">Loading sign in...</div>
                }
              />
            ) : (
              <SignUp
                routing="virtual"
                appearance={clerkAppearance}
                fallback={
                  <div className="auth-loading-inline">Loading sign up...</div>
                }
              />
            )}

            <p className="auth-mode-switch">
              {mode === "sign-in" ? "New to Tracy?" : "Already have an account?"}
              <button
                type="button"
                className="auth-switch-btn"
                onClick={() =>
                  setMode((current) =>
                    current === "sign-in" ? "sign-up" : "sign-in",
                  )
                }
              >
                {mode === "sign-in" ? "Create an account" : "Sign in"}
              </button>
            </p>
          </div>
        </div>
      </section>

      <footer className="auth-footer">
        © 2026 Tracy · Evidence-Grounded Incident Intelligence
      </footer>
    </main>
  );
}
