import { useState } from "react";

type Point = { label: string; value: number };

function niceMax(v: number) {
  if (v <= 0) return 4;
  const pow = 10 ** Math.floor(Math.log10(v));
  const n = v / pow;
  const step = n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10;
  return step * pow;
}

/** Single-series bar chart: thin bars with rounded tops, recessive grid, hover tooltip, hidden data table. */
export function BarChart({ title, data, color, format = String }: { title: string; data: Point[]; color: string; format?: (v: number) => string }) {
  const [hover, setHover] = useState<number | null>(null);
  const W = 560;
  const H = 170;
  const pad = { l: 40, r: 8, t: 10, b: 26 };
  const innerW = W - pad.l - pad.r;
  const innerH = H - pad.t - pad.b;
  const max = niceMax(Math.max(...data.map((d) => d.value)));
  const slot = innerW / data.length;
  const barW = Math.max(4, Math.min(22, slot - 2));
  const y = (v: number) => pad.t + innerH - (v / max) * innerH;
  const ticks = [0, max / 2, max];

  const bar = (x: number, v: number) => {
    const top = y(v);
    const h = pad.t + innerH - top;
    if (h <= 0) return "";
    const r = Math.min(4, h, barW / 2);
    const bottom = pad.t + innerH;
    return `M${x},${bottom} V${top + r} Q${x},${top} ${x + r},${top} H${x + barW - r} Q${x + barW},${top} ${x + barW},${top + r} V${bottom} Z`;
  };

  return (
    <figure className="chart">
      <figcaption>{title}</figcaption>
      <div className="chart__plot">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${title}, last ${data.length} days`} onMouseLeave={() => setHover(null)}>
          {ticks.map((t) => (
            <g key={t}>
              <line x1={pad.l} x2={W - pad.r} y1={y(t)} y2={y(t)} className="chart__grid" />
              <text x={pad.l - 6} y={y(t)} className="chart__tick" textAnchor="end" dominantBaseline="middle">
                {format(t)}
              </text>
            </g>
          ))}
          {data.map((d, i) => {
            const x = pad.l + i * slot + (slot - barW) / 2;
            return (
              <g key={d.label}>
                <path d={bar(x, d.value)} fill={color} opacity={hover === null || hover === i ? 1 : 0.45} />
                {(i % 2 === data.length % 2 || i === data.length - 1) && (
                  <text x={x + barW / 2} y={H - 8} className="chart__tick" textAnchor="middle">
                    {d.label.slice(5).replace("-", "/")}
                  </text>
                )}
                {/* larger invisible hit target */}
                <rect x={pad.l + i * slot} y={pad.t} width={slot} height={innerH} fill="transparent" onMouseEnter={() => setHover(i)} />
              </g>
            );
          })}
        </svg>
        {hover !== null && (
          <div className="chart__tip" style={{ left: `${((pad.l + hover * slot + slot / 2) / W) * 100}%` }}>
            <span>{new Date(data[hover].label).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" })}</span>
            <strong>{format(data[hover].value)}</strong>
          </div>
        )}
      </div>
      <table className="sr-only">
        <caption>{title}</caption>
        <tbody>
          {data.map((d) => (
            <tr key={d.label}>
              <th>{d.label}</th>
              <td>{format(d.value)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}
