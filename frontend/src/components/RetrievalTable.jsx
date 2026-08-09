const pct = (score) => `${Math.max(0, score * 100).toFixed(1)}%`;

export default function RetrievalTable({ evidence = [], gate }) {
  return (
    <section className="panel" id="retrieval">
      <div className="panel-header">
        <div>
          <span className="eyebrow">Retrieval observability</span>
          <h2>Evidence trace</h2>
          <p>The exact chunks below are the only operational context supplied to the LLM.</p>
        </div>
        {gate && (
          <span className={`gate-pill ${gate.sufficient ? "pass" : "fail"}`}>
            {gate.sufficient ? `PASS · ${gate.strength}` : "ABSTAIN"}
          </span>
        )}
      </div>

      {gate && (
        <div className="gate-summary">
          <div><span>Best score</span><strong>{pct(gate.best_score)}</strong></div>
          <div><span>Top-3 average</span><strong>{pct(gate.average_score)}</strong></div>
          <div><span>Gate threshold</span><strong>{pct(gate.threshold)}</strong></div>
          <p>{gate.reason}</p>
        </div>
      )}

      {!evidence.length ? (
        <div className="empty-state compact">
          <strong>No retrieval trace yet</strong>
          <span>Run an incident analysis to inspect ranked evidence.</span>
        </div>
      ) : (
        <div className="retrieval-list">
          {evidence.map((item) => (
            <article className="evidence-card" key={item.chunk_id}>
              <div className="evidence-rank">{item.evidence_id}</div>
              <div className="evidence-main">
                <div className="evidence-title-row">
                  <strong>{item.source}</strong>
                  <span>{pct(item.score)}</span>
                </div>
                <div className="metadata-row">
                  <span>{item.service}</span>
                  <span>{item.document_type}</span>
                  <span>lines {item.start_line}–{item.end_line}</span>
                </div>
                <pre>{item.text}</pre>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
