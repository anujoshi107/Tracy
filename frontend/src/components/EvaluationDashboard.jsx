const percent = (value) => `${(Number(value || 0) * 100).toFixed(1)}%`;

export default function EvaluationDashboard({
  data,
  loading,
  disabled = false,
  onRun,
}) {
  const metrics = data?.metrics;

  return (
    <section className="panel evaluation-panel" id="evaluation">
      <div className="panel-header">
        <div>
          <span className="eyebrow">Retrieval evaluation</span>
          <h2>Controlled incident benchmark</h2>
          <p>Hit@K and MRR measure whether the retriever ranks the known evidence correctly.</p>
        </div>
        <button onClick={onRun} disabled={loading || disabled}>
          {loading ? "Running benchmark..." : "Run evaluation"}
        </button>
      </div>

      {metrics ? (
        <>
          <div className="metric-grid">
            <div><span>Hit@1</span><strong>{percent(metrics.hit_at_1)}</strong></div>
            <div><span>Hit@3</span><strong>{percent(metrics.hit_at_3)}</strong></div>
            <div><span>MRR</span><strong>{Number(metrics.mrr).toFixed(3)}</strong></div>
            <div><span>Abstention</span><strong>{percent(metrics.abstention_accuracy)}</strong></div>
            <div><span>Overall pass</span><strong>{percent(metrics.overall_pass_rate)}</strong></div>
          </div>

          <div className="benchmark-list">
            {data.results.map((item) => (
              <div className="benchmark-row" key={item.id}>
                <span className={item.passed ? "case-pass" : "case-fail"}>{item.passed ? "PASS" : "CHECK"}</span>
                <strong>{item.id}</strong>
                <p>{item.question}</p>
                <small>{item.should_abstain ? `abstained: ${item.abstained}` : `top sources: ${item.retrieved_sources.slice(0, 3).join(", ")}`}</small>
              </div>
            ))}
          </div>
        </>
      ) : (
        <div className="empty-state compact">
          <strong>No benchmark results yet</strong>
          <span>
            {disabled
              ? "Select or create a knowledge base above before running evaluation."
              : "Run the controlled test suite after the knowledge base is indexed."}
          </span>
        </div>
      )}
    </section>
  );
}
