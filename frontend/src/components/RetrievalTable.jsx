const pct = (score) => `${Math.max(0, score * 100).toFixed(1)}%`;

const scoreTone = (score, threshold) => {
  if (typeof threshold === "number" && score < threshold) return "fail";
  if (score < 0.5) return "warn";
  return "";
};

export default function RetrievalTable({ evidence = [], gate }) {
  const gateTone = !gate?.sufficient
    ? "fail"
    : gate?.strength === "low"
      ? "warn"
      : "pass";

  return (
    <section className="panel" id="retrieval">
      <div className="panel-header">
        <div>
          <span className="eyebrow">Retrieval Observability</span>
          <h2>Evidence Trace</h2>
          <p>Exact ranked operational chunks supplied to the synthesis model.</p>
        </div>
        {gate && (
          <span className={`gate-pill ${gateTone}`}>
            {gate.sufficient ? `Pass · ${gate.strength}` : "Abstain"}
          </span>
        )}
      </div>

      {gate && (
        <div className="gate-summary">
          <div>
            <span>Best Match</span>
            <strong>{pct(gate.best_score)}</strong>
          </div>
          <div>
            <span>Top-3 Mean</span>
            <strong>{pct(gate.average_score)}</strong>
          </div>
          <div>
            <span>Gate Threshold</span>
            <strong>{pct(gate.threshold)}</strong>
          </div>
          <p>{gate.reason}</p>
        </div>
      )}

      {!evidence.length ? (
        <div className="empty-state compact">
          <strong>No retrieval trace yet</strong>
          <span>Run an incident investigation to inspect ranked evidence and similarity scores.</span>
        </div>
      ) : (
        <div className="retrieval-list">
          {evidence.map((item) => {
            const tone = scoreTone(item.score, gate?.threshold);
            const barWidth = `${Math.max(0, Math.min(100, item.score * 100))}%`;
            return (
              <article className="evidence-card" key={item.chunk_id}>
                <div className="evidence-rank">{item.evidence_id}</div>
                <div className="evidence-main">
                  <div className="evidence-title-row">
                    <strong>{item.source}</strong>
                    <div className="evidence-score-group">
                      <div className="similarity-bar" aria-hidden="true">
                        <div
                          className={`similarity-fill${tone ? ` ${tone}` : ""}`}
                          style={{ width: barWidth }}
                        />
                      </div>
                      <span className={`evidence-score-text${tone ? ` ${tone}` : ""}`}>
                        {pct(item.score)}
                      </span>
                    </div>
                  </div>
                  <div className="metadata-row">
                    <span>{item.service}</span>
                    <span>{item.document_type}</span>
                    <span>lines {item.start_line}–{item.end_line}</span>
                  </div>
                  <pre>{item.text}</pre>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
