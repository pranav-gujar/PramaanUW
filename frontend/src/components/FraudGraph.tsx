import React from "react";

interface GraphNode {
  id: string;
  label: string;
  type: "current_app" | "linked_app" | "property" | "phone" | "device";
  highlight: boolean;
}

interface GraphEdge {
  from: string;
  to: string;
  label: string;
  risk: boolean;
}

export const FraudGraph: React.FC<{
  graph: { has_collision: boolean; collision_apps: number; nodes: GraphNode[]; edges: GraphEdge[] };
}> = ({ graph }) => {
  if (!graph || !graph.nodes || graph.nodes.length === 0) return null;

  // Deterministic clean horizontal layout
  const leftApps = graph.nodes.filter((n) => n.type === "current_app");
  const entities = graph.nodes.filter((n) => n.type === "property" || n.type === "phone" || n.type === "device");
  const rightApps = graph.nodes.filter((n) => n.type === "linked_app");

  const pos: Record<string, { x: number; y: number }> = {};
  const rowH = Math.max(entities.length, rightApps.length, 1);
  const svgH = Math.max(210, rowH * 78 + 40);
  const svgW = 680;

  leftApps.forEach((n, i) => {
    pos[n.id] = { x: 110, y: svgH / 2 + i * 70 };
  });
  entities.forEach((n, i) => {
    const gap = svgH / (entities.length + 1);
    pos[n.id] = { x: svgW / 2, y: gap * (i + 1) };
  });
  rightApps.forEach((n, i) => {
    const gap = svgH / (rightApps.length + 1);
    pos[n.id] = { x: svgW - 110, y: gap * (i + 1) };
  });

  return (
    <div className="card p-5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Entity & Fraud Network Graph</h3>
          <p className="text-xs text-slate-500">
            Visual check across all applications in the database for reused properties, phone numbers, or devices.
          </p>
        </div>
        <span
          className={`px-2.5 py-1 rounded border text-[11px] font-semibold ${
            graph.has_collision
              ? "bg-red-50 text-red-800 border-red-200"
              : "bg-emerald-50 text-emerald-800 border-emerald-200"
          }`}
        >
          {graph.has_collision
            ? `${graph.collision_apps} Linked Application(s) Found`
            : "No Shared Entity Collisions"}
        </span>
      </div>

      <div className="border border-slate-200 rounded-md bg-slate-50/40 overflow-x-auto">
        <svg viewBox={`0 0 ${svgW} ${svgH}`} className="w-full min-w-[540px]" style={{ maxHeight: 280 }}>
          {/* Edges */}
          {graph.edges.map((e, i) => {
            const p1 = pos[e.from];
            const p2 = pos[e.to];
            if (!p1 || !p2) return null;
            const mx = (p1.x + p2.x) / 2;
            const my = (p1.y + p2.y) / 2;
            return (
              <g key={i}>
                <line
                  x1={p1.x}
                  y1={p1.y}
                  x2={p2.x}
                  y2={p2.y}
                  stroke={e.risk ? "#b91c1c" : "#cbd5e1"}
                  strokeWidth={e.risk ? 2.2 : 1.4}
                  strokeDasharray={e.risk ? "5 3" : undefined}
                />
                <rect x={mx - 38} y={my - 9} width={76} height={17} rx={3} fill="#ffffff" stroke={e.risk ? "#fca5a5" : "#e2e8f0"} />
                <text x={mx} y={my + 3} textAnchor="middle" fontSize="8.5" fontWeight={e.risk ? "700" : "500"} fill={e.risk ? "#991b1b" : "#64748b"}>
                  {e.label}
                </text>
              </g>
            );
          })}

          {/* Nodes */}
          {graph.nodes.map((n) => {
            const p = pos[n.id];
            if (!p) return null;
            const isApp = n.type === "current_app" || n.type === "linked_app";
            const fill = n.type === "linked_app" ? "#fef2f2" : n.highlight && !isApp ? "#fff7ed" : "#ffffff";
            const stroke = n.type === "linked_app" ? "#b91c1c" : n.type === "current_app" ? "#1e293b" : n.highlight ? "#b91c1c" : "#cbd5e1";
            const lines = n.label.split("\n");
            return (
              <g key={n.id}>
                <rect x={p.x - 76} y={p.y - 22} width={152} height={44} rx={7} fill={fill} stroke={stroke} strokeWidth={1.6} />
                <text x={p.x} y={p.y - 8} textAnchor="middle" fontSize="8" fontWeight="600" fill="#64748b">
                  {n.type === "current_app" ? "APPLICANT" : n.type === "linked_app" ? "COLLISION MATCH" : n.type.toUpperCase()}
                </text>
                <text x={p.x} y={p.y + 5} textAnchor="middle" fontSize="9.5" fontWeight="600" fill="#0f172a">
                  {lines[0].slice(0, 24)}
                </text>
                {lines[1] && (
                  <text x={p.x} y={p.y + 16} textAnchor="middle" fontSize="8.5" fill="#64748b">
                    {lines[1]}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
};
