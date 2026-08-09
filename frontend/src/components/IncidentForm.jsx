export default function IncidentForm({
  question,
  setQuestion,
  service,
  setService,
  loading,
  onAnalyze,
  onClear,
  onUpload,
  uploadStatus,
}) {
  return (
    <section className="panel input-panel" id="investigate">
      <div className="panel-header">
        <div>
          <span className="eyebrow">Incident input</span>
          <h2>Investigate a failure</h2>
          <p>Describe the symptom. Tracy retrieves operational evidence before generating an RCA.</p>
        </div>
        <span className="tag">RAG</span>
      </div>

      <textarea
        value={question}
        onChange={(event) => setQuestion(event.target.value)}
        placeholder="Example: Payment API is returning 503 after repeated database timeouts. What is the likely root cause?"
      />

      <label className="field-label">
        Optional service filter
        <input
          className="text-input"
          value={service}
          onChange={(event) => setService(event.target.value)}
          placeholder="payment, auth, database..."
        />
      </label>

      <div className="action-buttons">
        <button onClick={onAnalyze} disabled={loading || !question.trim()}>
          {loading ? "Retrieving evidence..." : "Run Root Cause Analysis"}
        </button>
        <button className="secondary-btn" onClick={onClear}>Clear</button>
      </div>

      <div className="upload-box">
        <div>
          <strong>Knowledge ingestion</strong>
          <span>Upload .log, .txt, or .md. The backend chunks, embeds, and indexes it.</span>
        </div>
        <label className="custom-upload">
          <input
            type="file"
            accept=".txt,.log,.md"
            hidden
            onChange={(event) => onUpload(event.target.files?.[0])}
          />
          {uploadStatus || "Choose knowledge file"}
        </label>
      </div>
    </section>
  );
}
