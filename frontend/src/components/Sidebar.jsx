import { useState } from "react";
import { TracyIcon } from "./TracyLogo";

const NAV_ITEMS = [
  {
    id: "investigate",
    label: "Investigate",
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <circle cx="11" cy="11" r="7" />
        <path d="m20 20-3.5-3.5" />
      </svg>
    ),
  },
  {
    id: "retrieval",
    label: "Evidence Trace",
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M4 6h16M4 12h10M4 18h14" />
        <circle cx="19" cy="12" r="2" />
      </svg>
    ),
  },
  {
    id: "evaluation",
    label: "Evaluation",
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M5 19V11M12 19V5M19 19v-7" />
      </svg>
    ),
  },
];

export default function Sidebar() {
  const [activeId, setActiveId] = useState("investigate");

  return (
    <aside className="sidebar" aria-label="Workspace navigation">
      <div className="tracy-brand">
        <TracyIcon size={34} />
        <div className="tracy-brand-text">
          <span className="tracy-brand-name">Tracy</span>
          <span className="tracy-brand-sub">Incident Intelligence</span>
        </div>
      </div>

      <div className="sidebar-section">
        <span className="sidebar-section-label">Workspace</span>
        <nav className="sidebar-nav">
          {NAV_ITEMS.map((item) => {
            const isActive = activeId === item.id;
            return (
              <a
                key={item.id}
                href={`#${item.id}`}
                className={`sidebar-link${isActive ? " active" : ""}`}
                aria-current={isActive ? "location" : undefined}
                onClick={() => setActiveId(item.id)}
              >
                {item.icon}
                <span>{item.label}</span>
              </a>
            );
          })}
        </nav>
      </div>

      <div className="side-card">
        <span className="side-card-eyebrow">Core Guarantee</span>
        <strong>Evidence before answer</strong>
        <p>Insufficient retrieval triggers abstention instead of speculative diagnoses.</p>
      </div>
    </aside>
  );
}
