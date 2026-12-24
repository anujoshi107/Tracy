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
          <span className="eyebrow">Retrieval Benchmark</span>
          <h2>Controlled Evaluation Suite</h2>
          <p>Measures Hit@K, Mean Reciprocal Rank, and abstention precision across 18 scenarios.</p>
        </div>
        <button
          type="button"
          className="tracy-btn"
          onClick={onRun}
          disabled={loading || disabled}
        >
          {loading ? "Running Benchmark..." : "Run Evaluation"}
        </button>
      </div>

      {metrics ? (
        <>
          <div className="metric-grid">
            <div>
              <span>Hit@1</span>
              <strong>{percent(metrics.hit_at_1)}</strong>
            </div>
            <div>
              <span>Hit@3</span>
              <strong>{percent(metrics.hit_at_3)}</strong>
            </div>
            <div>
              <span>MRR</span>
              <strong>{Number(metrics.mrr).toFixed(3)}</strong>
            </div>
            <div>
              <span>Abstention Accuracy</span>
              <strong>{percent(metrics.abstention_accuracy)}</strong>
            </div>
            <div>
              <span>Overall Pass Rate</span>
              <strong>{percent(metrics.overall_pass_rate)}</strong>
            </div>
          </div>

          <div className="benchmark-list">
            {data.results.map((item) => (
              <div className="benchmark-row" key={item.id}>
                <span className={item.passed ? "case-pass" : "case-fail"}>
                  {item.passed ? "Pass" : "Review"}
                </span>
                <strong>{item.id}</strong>
                <p>{item.question}</p>
                <small>
                  {item.should_abstain
                    ? `Abstained: ${item.abstained ? "Yes" : "No"}`
                    : `RR ${Number(item.reciprocal_rank ?? 0).toFixed(2)} · Top: ${item.retrieved_sources.slice(0, 3).join(", ")}`}
                </small>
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
              : "Run the controlled suite against a seeded benchmark knowledge base."}
          </span>
        </div>
      )}
    </section>
  );
}
