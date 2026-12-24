import { useCallback, useEffect, useRef, useState } from "react";
import {
  ClerkLoaded,
  ClerkLoading,
  Show,
  SignOutButton,
  UserButton,
  useAuth,
  useUser,
} from "@clerk/react";
import AuthScreen from "./components/AuthScreen";
import Sidebar from "./components/Sidebar";
import { TracyIcon } from "./components/TracyLogo";
import IncidentForm from "./components/IncidentForm";
import RcaCard from "./components/RcaCard";
import RetrievalTable from "./components/RetrievalTable";
import EvaluationDashboard from "./components/EvaluationDashboard";
import {
  analyzeIncident,
  configureApiAuth,
  createKnowledgeBase,
  getHealth,
  getKnowledgeStats,
  listKnowledgeBases,
  runRetrievalEvaluation,
  uploadKnowledge,
} from "./services/api";
import "./App.css";

const userButtonAppearance = {
  variables: {
    colorPrimary: "#D9AD56",
    colorBackground: "#0B0B0A",
    colorForeground: "#F7F7F5",
    colorMuted: "#121210",
    colorMutedForeground: "#9B9B96",
    colorInput: "#050505",
    colorInputForeground: "#F7F7F5",
    colorBorder: "rgba(217, 173, 86, 0.2)",
  },
};

function AuthenticatedDashboard() {
  const { getToken } = useAuth();
  const { user } = useUser();

  const [question, setQuestion] = useState("");
  const [service, setService] = useState("");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [health, setHealth] = useState(null);
  const [stats, setStats] = useState(null);
  const [uploadStatus, setUploadStatus] = useState("");
  const [evaluation, setEvaluation] = useState(null);
  const [evaluationLoading, setEvaluationLoading] = useState(false);

  const [knowledgeBases, setKnowledgeBases] = useState([]);
  const [knowledgeBasesLoading, setKnowledgeBasesLoading] = useState(true);
  const [selectedKbId, setSelectedKbId] = useState("");
  const [showCreateKb, setShowCreateKb] = useState(false);
  const [newKbName, setNewKbName] = useState("");
  const [newKbDescription, setNewKbDescription] = useState("");
  const [creatingKb, setCreatingKb] = useState(false);

  const unauthorizedHandledRef = useRef(false);

  const clearPrivateState = useCallback(() => {
    setQuestion("");
    setService("");
    setResult(null);
    setStats(null);
    setUploadStatus("");
    setEvaluation(null);
    setKnowledgeBases([]);
    setSelectedKbId("");
    setNewKbName("");
    setNewKbDescription("");
    setShowCreateKb(false);
  }, []);

  const refreshHealth = useCallback(async () => {
    try {
      const healthData = await getHealth();
      setHealth(healthData);
    } catch {
      setHealth({ status: "offline" });
    }
  }, []);

  const refreshStats = useCallback(async (kbId) => {
    if (!kbId) {
      setStats(null);
      return;
    }
    try {
      const statsData = await getKnowledgeStats(kbId);
      setStats(statsData);
    } catch (requestError) {
      setStats(null);
      if (requestError?.response?.status !== 401) {
        setError(
          requestError?.response?.data?.detail ||
            "Unable to load knowledge base statistics.",
        );
      }
    }
  }, []);

  // Register Clerk session token retrieval and perform initial authenticated load.
  useEffect(() => {
    let cancelled = false;
    unauthorizedHandledRef.current = false;

    configureApiAuth({
      getToken: () => getToken(),
      onUnauthorized: (requestError) => {
        if (unauthorizedHandledRef.current || cancelled) return;
        unauthorizedHandledRef.current = true;
        clearPrivateState();
        setError(
          requestError?.response?.data?.detail ||
            "Your session is invalid or expired. Please sign in again.",
        );
      },
    });

    getHealth()
      .then((healthData) => {
        if (!cancelled) setHealth(healthData);
      })
      .catch(() => {
        if (!cancelled) setHealth({ status: "offline" });
      });

    listKnowledgeBases()
      .then((items) => {
        if (cancelled) return;
        setKnowledgeBases(items);
        setSelectedKbId((current) => {
          if (current && items.some((kb) => kb.id === current)) {
            return current;
          }
          return items[0]?.id || "";
        });
        if (items.length === 0) {
          setShowCreateKb(true);
        }
      })
      .catch((requestError) => {
        if (cancelled) return;
        setKnowledgeBases([]);
        setSelectedKbId("");
        if (requestError?.response?.status !== 401) {
          setError(
            requestError?.response?.data?.detail ||
              "Unable to load your knowledge bases.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setKnowledgeBasesLoading(false);
      });

    return () => {
      cancelled = true;
      configureApiAuth({});
    };
  }, [clearPrivateState, getToken]);

  // Fetch statistics whenever the active knowledge base changes.
  useEffect(() => {
    if (!selectedKbId) return;
    let cancelled = false;

    getKnowledgeStats(selectedKbId)
      .then((statsData) => {
        if (!cancelled) setStats(statsData);
      })
      .catch((requestError) => {
        if (cancelled) return;
        setStats(null);
        if (requestError?.response?.status !== 401) {
          setError(
            requestError?.response?.data?.detail ||
              "Unable to load knowledge base statistics.",
          );
        }
      });

    return () => {
      cancelled = true;
    };
  }, [selectedKbId]);

  const handleSelectKnowledgeBase = (event) => {
    const nextKbId = event.target.value;
    setSelectedKbId(nextKbId);
    setResult(null);
    setStats(null);
    setEvaluation(null);
    setUploadStatus("");
    setError("");
  };

  const handleCreateKnowledgeBase = async (event) => {
    event.preventDefault();
    const trimmedName = newKbName.trim();
    if (!trimmedName) return;

    setCreatingKb(true);
    setError("");
    try {
      const created = await createKnowledgeBase({
        name: trimmedName,
        description: newKbDescription,
      });
      setKnowledgeBases((prev) => [created, ...prev]);
      setSelectedKbId(created.id);
      setStats(null);
      setResult(null);
      setEvaluation(null);
      setUploadStatus("");
      setNewKbName("");
      setNewKbDescription("");
      setShowCreateKb(false);
    } catch (requestError) {
      setError(
        requestError?.response?.data?.detail ||
          "Unable to create knowledge base.",
      );
    } finally {
      setCreatingKb(false);
    }
  };

  const handleAnalyze = async () => {
    if (!selectedKbId) {
      setError("Select or create a knowledge base first.");
      return;
    }

    setLoading(true);
    setError("");
    try {
      setResult(
        await analyzeIncident({
          knowledgeBaseId: selectedKbId,
          question,
          service,
        }),
      );
    } catch (requestError) {
      setResult(null);
      setError(
        requestError?.response?.data?.detail ||
          "Analysis failed. Check FastAPI and Ollama.",
      );
    } finally {
      setLoading(false);
    }
  };

  const handleUpload = async (file) => {
    if (!file) return;
    if (!selectedKbId) {
      setUploadStatus("Select a knowledge base first");
      return;
    }

    setUploadStatus("Indexing...");
    setError("");
    try {
      const data = await uploadKnowledge(file, {
        knowledgeBaseId: selectedKbId,
        service,
      });
      setUploadStatus(`${data.filename}: ${data.chunks_indexed} chunks indexed`);
      await Promise.all([refreshHealth(), refreshStats(selectedKbId)]);
    } catch (requestError) {
      setUploadStatus(
        requestError?.response?.data?.detail || "Upload failed",
      );
    }
  };

  const handleEvaluation = async () => {
    if (!selectedKbId) {
      setError("Select or create a knowledge base first.");
      return;
    }

    setEvaluationLoading(true);
    setError("");
    try {
      setEvaluation(await runRetrievalEvaluation(selectedKbId));
    } catch (requestError) {
      setEvaluation(null);
      setError(
        requestError?.response?.data?.detail ||
          "Retrieval evaluation failed.",
      );
    } finally {
      setEvaluationLoading(false);
    }
  };

  const clearSession = () => {
    setQuestion("");
    setService("");
    setResult(null);
    setError("");
  };

  const selectedKb = knowledgeBases.find((kb) => kb.id === selectedKbId);
  const displayEmail = user?.primaryEmailAddress?.emailAddress || user?.fullName || "";
  const embeddingModelLabel = stats?.embedding_model
    ? stats.embedding_model.split("/").pop()
    : health?.embedding_model
      ? health.embedding_model.split("/").pop()
      : "—";

  return (
    <main className="app-shell">
      <Sidebar />

      <section className="workspace">
        <header className="topbar">
          <div className="topbar-title-group">
            <span className="eyebrow">Operations Console</span>
            <h1>Incident Intelligence</h1>
            <p className="topbar-subtitle">
              Evidence-grounded root cause analysis across isolated knowledge bases.
            </p>
          </div>

          <div className="topbar-actions">
            <div
              className={`system-status ${health?.status === "healthy" ? "online" : "offline"}`}
            >
              <span className="pulse" />
              {health?.status === "healthy" ? "Backend healthy" : "Backend offline"}
            </div>

            <div className="account-controls">
              {displayEmail && (
                <span className="account-email" title={displayEmail}>
                  {displayEmail}
                </span>
              )}
              <UserButton appearance={userButtonAppearance} />
              <SignOutButton>
                <button
                  type="button"
                  className="tracy-btn-secondary signout-btn"
                  onClick={clearPrivateState}
                >
                  Sign out
                </button>
              </SignOutButton>
            </div>
          </div>
        </header>

        <section className="panel kb-panel" aria-label="Knowledge base selector">
          <div className="kb-bar">
            <div className="kb-selector-group">
              <div className="kb-label-row">
                <label htmlFor="kb-select">Active Knowledge Base</label>
                {selectedKb && (
                  <span className="kb-active-pill">Active</span>
                )}
              </div>
              <select
                id="kb-select"
                className="tracy-select kb-select"
                value={selectedKbId}
                onChange={handleSelectKnowledgeBase}
                disabled={knowledgeBasesLoading || knowledgeBases.length === 0}
              >
                {knowledgeBasesLoading ? (
                  <option value="">Loading knowledge bases...</option>
                ) : knowledgeBases.length === 0 ? (
                  <option value="">No knowledge bases yet</option>
                ) : (
                  knowledgeBases.map((kb) => (
                    <option key={kb.id} value={kb.id}>
                      {kb.name}
                    </option>
                  ))
                )}
              </select>
              {selectedKb?.description && (
                <small className="kb-description">{selectedKb.description}</small>
              )}
            </div>

            <button
              type="button"
              className="tracy-btn-secondary"
              onClick={() => setShowCreateKb((open) => !open)}
            >
              {showCreateKb ? "Cancel" : "+ New Knowledge Base"}
            </button>
          </div>

          {showCreateKb && (
            <form className="kb-create-form" onSubmit={handleCreateKnowledgeBase}>
              <input
                type="text"
                className="tracy-input"
                value={newKbName}
                onChange={(event) => setNewKbName(event.target.value)}
                placeholder="Knowledge base name (e.g. Production Payments)"
                maxLength={255}
                required
              />
              <input
                type="text"
                className="tracy-input"
                value={newKbDescription}
                onChange={(event) => setNewKbDescription(event.target.value)}
                placeholder="Scope or service notes (optional)"
                maxLength={2000}
              />
              <button
                type="submit"
                className="tracy-btn"
                disabled={creatingKb || !newKbName.trim()}
              >
                {creatingKb ? "Creating..." : "Create"}
              </button>
            </form>
          )}
        </section>

        <section className="stats-grid" aria-label="Knowledge base statistics">
          <div className="stat-card">
            <span>Indexed Chunks</span>
            <strong>{stats?.chunks ?? "—"}</strong>
          </div>
          <div className="stat-card">
            <span>Knowledge Sources</span>
            <strong>{stats?.sources ?? "—"}</strong>
          </div>
          <div className="stat-card">
            <span>Covered Services</span>
            <strong>{stats?.services ?? "—"}</strong>
          </div>
          <div className="stat-card">
            <span>Embedding Model</span>
            <strong className="model-name">{embeddingModelLabel}</strong>
          </div>
        </section>

        {error && (
          <div className="error-banner" role="alert">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <circle cx="12" cy="12" r="9" />
              <path d="M12 8v5M12 16h.01" />
            </svg>
            <span>{error}</span>
          </div>
        )}

        <section className="primary-grid">
          <IncidentForm
            question={question}
            setQuestion={setQuestion}
            service={service}
            setService={setService}
            loading={loading}
            disabled={!selectedKbId}
            onAnalyze={handleAnalyze}
            onClear={clearSession}
            onUpload={handleUpload}
            uploadStatus={uploadStatus}
          />
          <RcaCard result={result} />
        </section>

        <RetrievalTable
          evidence={result?.retrieved_evidence || []}
          gate={result?.evidence_gate}
        />
        <EvaluationDashboard
          data={evaluation}
          loading={evaluationLoading}
          disabled={!selectedKbId}
          onRun={handleEvaluation}
        />
      </section>
    </main>
  );
}

function App() {
  const { userId } = useAuth();

  return (
    <>
      <ClerkLoading>
        <main className="auth-loading-screen">
          <div className="panel auth-loading-card">
            <TracyIcon size={38} />
            <strong>Loading Tracy...</strong>
            <span>Verifying your authentication session.</span>
          </div>
        </main>
      </ClerkLoading>

      <ClerkLoaded>
        <Show when="signed-out">
          <AuthScreen />
        </Show>

        <Show when="signed-in">
          <AuthenticatedDashboard key={userId || "signed-in"} />
        </Show>
      </ClerkLoaded>
    </>
  );
}

export default App;
