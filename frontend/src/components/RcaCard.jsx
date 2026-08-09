export default function RcaCard({ result }) {
  if (!result) {
    return (
      <section className="panel report-panel">
        <div className="panel-header">
          <div>
            <span className="eyebrow">Grounded generation</span>
            <h2>Structured RCA</h2>
          </div>
        </div>
        <div className="empty-state">
          <strong>No RCA generated yet</strong>
          <span>Tracy will first retrieve and validate evidence.</span>
        </div>
      </section>
    );
  }

  if (result.abstained) {
    return (
      <section className="panel report-panel">
        <div className="panel-header">
          <div>
            <span className="eyebrow">Evidence gate</span>
            <h2>Analysis withheld</h2>
          </div>
          <span className="gate-pill fail">INSUFFICIENT EVIDENCE</span>
        </div>
        <div className="abstain-card">
          <strong>Tracy did not generate a root cause.</strong>
          <p>{result.evidence_gate.reason}</p>
          <span>This prevents a confident-looking diagnosis from weak operational context.</span>
        </div>
      </section>
    );
  }

  const report = result.report;
  const evidenceById = Object.fromEntries(
    result.retrieved_evidence.map((item) => [item.evidence_id, item])
  );

  return (
    <section className="panel report-panel">
      <div className="panel-header">
        <div>
          <span className="eyebrow">Grounded generation</span>
          <h2>Structured RCA</h2>
          <p>Generated only from evidence that passed the relevance gate.</p>
        </div>
        <span className="gate-pill pass">{result.evidence_gate.strength.toUpperCase()} EVIDENCE</span>
      </div>

      <div className="report-grid">
        <article className="report-card-item root-cause">
          <span>Root cause</span>
          <p>{report.root_cause}</p>
        </article>

        <article className="report-card-item citations">
          <span>Supporting citations</span>
          <div className="citation-list">
            {report.evidence_ids.length ? report.evidence_ids.map((id) => {
              const source = evidenceById[id];
              return (
                <div className="citation" key={id}>
                  <strong>{id}</strong>
                  <div>
                    <b>{source?.source || "Retrieved evidence"}</b>
                    {source && <small>{source.service} · lines {source.start_line}–{source.end_line}</small>}
                  </div>
                </div>
              );
            }) : <p>No citation IDs returned by the model.</p>}
          </div>
        </article>

        <article className="report-card-item">
          <span>Remediation</span>
          <ul>{report.remediation.map((item, index) => <li key={index}>{item}</li>)}</ul>
        </article>

        <article className="report-card-item">
          <span>Preventive actions</span>
          <ul>{report.preventive_actions.map((item, index) => <li key={index}>{item}</li>)}</ul>
        </article>
      </div>
    </section>
  );
}
