import { useEffect, useState } from "react";
import Sidebar from "./components/Sidebar";
import IncidentForm from "./components/IncidentForm";
import RcaCard from "./components/RcaCard";
import RetrievalTable from "./components/RetrievalTable";
import EvaluationDashboard from "./components/EvaluationDashboard";
import {
  analyzeIncident,
  getHealth,
  getKnowledgeStats,
  runRetrievalEvaluation,
  uploadKnowledge,
} from "./services/api";
import "./App.css";

function App() {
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

  const refreshSystem = async () => {
    try {
      const [healthData, statsData] = await Promise.all([getHealth(), getKnowledgeStats()]);
      setHealth(healthData);
      setStats(statsData);
    } catch {
      setHealth({ status: "offline" });
    }
  };

  useEffect(() => {
    refreshSystem();
  }, []);

  const handleAnalyze = async () => {
    setLoading(true);
    setError("");
    try {
      setResult(await analyzeIncident({ question, service }));
    } catch (requestError) {
      setResult(null);
      setError(requestError?.response?.data?.detail || "Analysis failed. Check FastAPI and Ollama.");
    } finally {
      setLoading(false);
    }
  };

  const handleUpload = async (file) => {
    if (!file) return;
    setUploadStatus("Indexing...");
    try {
      const data = await uploadKnowledge(file);
      setUploadStatus(`${data.filename}: ${data.chunks_indexed} chunks indexed`);
      await refreshSystem();
    } catch (requestError) {
      setUploadStatus(requestError?.response?.data?.detail || "Upload failed");
    }
  };

  const handleEvaluation = async () => {
    setEvaluationLoading(true);
    try {
      setEvaluation(await runRetrievalEvaluation());
    } catch {
      setEvaluation(null);
      setError("Retrieval evaluation failed.");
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

  return (
    <main className="app-shell">
      <Sidebar />

      <section className="workspace">
        <header className="topbar">
          <div>
            <span className="eyebrow">Tracy · AI Operations Platform</span>
            <h1>Incident intelligence with traceable evidence</h1>
            <p>Semantic retrieval over logs, runbooks, and historical incidents before structured RCA generation.</p>
          </div>
          <div className={`system-status ${health?.status === "healthy" ? "online" : "offline"}`}>
            <span className="pulse" />
            {health?.status === "healthy" ? "Backend healthy" : "Backend offline"}
          </div>
        </header>

        <section className="stats-grid">
          <div className="stat-card"><span>Indexed chunks</span><strong>{stats?.chunks ?? "—"}</strong></div>
          <div className="stat-card"><span>Knowledge sources</span><strong>{stats?.sources ?? "—"}</strong></div>
          <div className="stat-card"><span>Services</span><strong>{stats?.services ?? "—"}</strong></div>
          <div className="stat-card"><span>Embedding model</span><strong className="model-name">all-MiniLM-L6-v2</strong></div>
        </section>

        {error && <div className="error-banner">{error}</div>}

        <section className="primary-grid">
          <IncidentForm
            question={question}
            setQuestion={setQuestion}
            service={service}
            setService={setService}
            loading={loading}
            onAnalyze={handleAnalyze}
            onClear={clearSession}
            onUpload={handleUpload}
            uploadStatus={uploadStatus}
          />
          <RcaCard result={result} />
        </section>

        <RetrievalTable evidence={result?.retrieved_evidence || []} gate={result?.evidence_gate} />
        <EvaluationDashboard data={evaluation} loading={evaluationLoading} onRun={handleEvaluation} />
      </section>
    </main>
  );
}

export default App;
