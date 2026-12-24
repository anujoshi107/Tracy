export default function RcaCard({ result }) {
  if (!result) {
    return (
      <section className="panel report-panel">
        <div className="panel-header">
          <div>
            <span className="eyebrow">Grounded Synthesis</span>
            <h2>Root Cause Analysis</h2>
          </div>
        </div>
        <div className="empty-state">
          <strong>No analysis generated</strong>
          <span>Submit an incident query to retrieve evidence and synthesize a root cause hypothesis.</span>
        </div>
      </section>
    );
  }

  if (result.abstained) {
    return (
      <section className="panel report-panel">
        <div className="panel-header">
          <div>
            <span className="eyebrow">Evidence Gate</span>
            <h2>Analysis Withheld</h2>
          </div>
          <span className="gate-pill fail">Insufficient Evidence</span>
        </div>
        <div className="abstain-card">
          <strong>Tracy withheld a root cause hypothesis</strong>
          <p>{result.evidence_gate.reason}</p>
          <span>Tracy abstains when retrieved context falls below the relevance threshold.</span>
        </div>
      </section>
    );
  }

  const report = result.report;
  const strength = result.evidence_gate.strength;
  const isWeak = strength === "low";
  const evidenceById = Object.fromEntries(
    result.retrieved_evidence.map((item) => [item.evidence_id, item])
  );

  return (
    <section className="panel report-panel">
      <div className="panel-header">
        <div>
          <span className="eyebrow">Grounded Synthesis</span>
          <h2>Root Cause Analysis</h2>
          <p>Hypothesis synthesized strictly from evidence that cleared the relevance gate.</p>
        </div>
        <span className={`gate-pill ${isWeak ? "warn" : "pass"}`}>
          {strength.toUpperCase()} Evidence
        </span>
      </div>

      <div className="report-grid">
        <article className={`report-card-item root-cause${isWeak ? " weak" : ""}`}>
          <span>Likely Root Cause</span>
          <p>{report.root_cause}</p>
        </article>

        <article className="report-card-item citations">
          <span>Supporting Citations</span>
          <div className="citation-list">
            {report.evidence_ids.length ? (
              report.evidence_ids.map((id) => {
                const source = evidenceById[id];
                return (
                  <div className="citation" key={id}>
                    <strong>{id}</strong>
                    <div>
                      <b>{source?.source || "Retrieved evidence"}</b>
                      {source && (
                        <small>
                          {source.service} · lines {source.start_line}–{source.end_line}
                        </small>
                      )}
                    </div>
                  </div>
                );
              })
            ) : (
              <p>No citation IDs returned by the model.</p>
            )}
          </div>
        </article>

        <article className="report-card-item">
          <span>Immediate Remediation</span>
          <ul>
            {report.remediation.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        </article>

        <article className="report-card-item">
          <span>Preventive Actions</span>
          <ul>
            {report.preventive_actions.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        </article>
      </div>
    </section>
  );
}
