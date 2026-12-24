export default function IncidentForm({
  question,
  setQuestion,
  service,
  setService,
  loading,
  disabled = false,
  onAnalyze,
  onClear,
  onUpload,
  uploadStatus,
}) {
  return (
    <section className="panel input-panel" id="investigate">
      <div className="panel-header">
        <div>
          <span className="eyebrow">Incident Input</span>
          <h2>Investigate Failure</h2>
          <p>Describe symptoms and impact to retrieve matching operational evidence.</p>
        </div>
        <span className="tag">Semantic RAG</span>
      </div>

      <label className="field-label" htmlFor="incident-question">
        Symptom &amp; Impact
        <textarea
          id="incident-question"
          className="tracy-textarea"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="e.g. Payment API is returning HTTP 503 following repeated database connection pool timeouts. What is the likely root cause?"
        />
      </label>

      <label className="field-label" htmlFor="service-filter">
        Service Scope (Optional)
        <input
          id="service-filter"
          className="tracy-input"
          value={service}
          onChange={(event) => setService(event.target.value)}
          placeholder="payment, auth, database..."
        />
      </label>

      <div className="action-buttons">
        <button
          type="button"
          className="tracy-btn"
          onClick={onAnalyze}
          disabled={loading || disabled || !question.trim()}
        >
          {loading ? "Retrieving Evidence..." : "Run Root Cause Analysis"}
        </button>
        <button
          type="button"
          className="tracy-btn-secondary"
          onClick={onClear}
        >
          Clear
        </button>
      </div>

      <div className="upload-box">
        <div className="upload-box-header">
          <strong>Ingest Knowledge</strong>
          <span>
            {disabled
              ? "Select or create a knowledge base above before uploading files."
              : "Upload .log, .txt, or .md files to chunk, embed, and index into pgvector."}
          </span>
        </div>
        <label className={`custom-upload${disabled ? " disabled" : ""}`}>
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.9"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M12 16V4" />
            <path d="m7 9 5-5 5 5" />
            <path d="M4 16v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2" />
          </svg>
          <input
            type="file"
            accept=".txt,.log,.md"
            hidden
            disabled={disabled}
            onChange={(event) => {
              const selected = event.target.files?.[0];
              event.target.value = "";
              onUpload(selected);
            }}
          />
          <span>{uploadStatus || "Upload Knowledge File"}</span>
        </label>
      </div>
    </section>
  );
}
