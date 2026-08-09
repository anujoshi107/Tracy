export default function Sidebar() {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="logo">T</div>
        <div>
          <h3>Tracy</h3>
          <span>Incident Intelligence</span>
        </div>
      </div>

      <nav>
        <a className="active" href="#investigate">Investigate</a>
        <a href="#retrieval">Evidence Trace</a>
        <a href="#evaluation">Evaluation</a>
      </nav>

      <div className="side-card">
        <span>Design principle</span>
        <strong>Evidence before answer</strong>
        <p>Weak retrieval causes Tracy to abstain instead of inventing an RCA.</p>
      </div>
    </aside>
  );
}
