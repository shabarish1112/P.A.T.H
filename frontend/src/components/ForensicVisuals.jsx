import { DataTable } from './DataTable';

export function EvaluationCurve({ title, points, xLabel, yLabel }) {
  if (!points?.length) return <p>{title}: unavailable without both label classes.</p>;
  return (
    <figure className="chart-wrap">
      <figcaption>{title}</figcaption>
      <svg
        className="line-chart"
        viewBox="0 0 400 240"
        role="img"
        aria-label={`${title}: ${xLabel} versus ${yLabel}`}
      >
        <line className="grid-line" x1="45" y1="200" x2="375" y2="200" />
        <line className="grid-line" x1="45" y1="200" x2="45" y2="20" />
        <polyline
          className="line current"
          fill="none"
          points={points.map(([x, y]) => `${45 + x * 330},${200 - y * 180}`).join(' ')}
        />
        <text className="chart-axis" x="45" y="220">
          0
        </text>
        <text className="chart-axis" x="365" y="220">
          1
        </text>
        <text className="chart-axis" x="150" y="235">
          {xLabel}
        </text>
        <text className="chart-axis" x="5" y="15">
          {yLabel}
        </text>
      </svg>
      <details>
        <summary>View {title} values</summary>
        <DataTable
          label={`${title} values`}
          rows={points.map(([x, y], index) => ({ index, x, y }))}
          rowKey={(row) => row.index}
          columns={[
            { key: 'x', label: xLabel },
            { key: 'y', label: yLabel },
          ]}
        />
      </details>
    </figure>
  );
}

export function RelationshipDiagram({ nodes, edges }) {
  if (!nodes?.length) return <p>No stored relationships exist at this cutoff.</p>;
  const displayed = nodes.slice(0, 30);
  const positions = Object.fromEntries(
    displayed.map((node, index) => [
      node.id,
      {
        x: 350 + 260 * Math.cos((index * 2 * Math.PI) / displayed.length),
        y: 210 + 155 * Math.sin((index * 2 * Math.PI) / displayed.length),
      },
    ]),
  );
  return (
    <figure className="chart-wrap">
      <figcaption>
        Stored relationship overview · first {displayed.length} nodes; complete bounded evidence
        below
      </figcaption>
      <svg
        viewBox="0 0 700 420"
        className="line-chart"
        role="img"
        aria-label="Evidence-backed historical contractor relationship graph"
      >
        {edges
          .filter((edge) => positions[edge.source] && positions[edge.target])
          .map((edge) => (
            <line
              key={`${edge.source}-${edge.target}-${edge.evidence.id}`}
              className="grid-line"
              x1={positions[edge.source].x}
              y1={positions[edge.source].y}
              x2={positions[edge.target].x}
              y2={positions[edge.target].y}
            >
              <title>
                {edge.relationship}: {edge.evidence.id}
              </title>
            </line>
          ))}
        {displayed.map((node) => (
          <g key={node.id}>
            <circle cx={positions[node.id].x} cy={positions[node.id].y} r="7" fill="var(--accent)">
              <title>{node.id}</title>
            </circle>
            <text
              className="chart-axis"
              x={positions[node.id].x}
              y={positions[node.id].y - 12}
              textAnchor="middle"
            >
              {node.entity_id}
            </text>
          </g>
        ))}
      </svg>
    </figure>
  );
}
