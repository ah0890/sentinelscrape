import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import {
  Bar,
  BarChart,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  CartesianGrid,
} from "recharts";
import { api } from "../api.js";
import StatusBadge from "../components/StatusBadge.jsx";

function ChartTooltip({ active, payload, label }) {
  if (!active || !payload || !payload.length) return null;
  const point = payload[0].payload;
  return (
    <div className="rounded-md border border-[var(--border)] bg-[var(--surface-1)] px-3 py-2 text-xs shadow-lg">
      <div className="font-medium text-[var(--text-primary)]">{label}</div>
      <div className="tabular-nums mt-1 text-[var(--text-secondary)]">
        {point.items_scraped} items scraped
      </div>
      {point.drift_warning && (
        <div className="mt-1 font-medium" style={{ color: "var(--status-warning)" }}>
          ⚠ selector drift ({point.fallback_selector_used_count} fallbacks)
        </div>
      )}
    </div>
  );
}

export default function SpiderDetail() {
  const { id } = useParams();
  const [spider, setSpider] = useState(null);
  const [runs, setRuns] = useState([]);
  const [expandedId, setExpandedId] = useState(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      const [spiderData, runsData] = await Promise.all([
        api.getSpider(id),
        api.listSpiderRuns(id, { page: 1, pageSize: 20 }),
      ]);
      if (cancelled) return;
      setSpider(spiderData);
      setRuns(runsData.items);
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [id]);

  if (!spider) return <div className="text-sm text-[var(--text-muted)]">Loading…</div>;

  const chartData = [...runs]
    .sort((a, b) => new Date(a.started_at) - new Date(b.started_at))
    .map((r) => ({
      ...r,
      label: new Date(r.started_at).toLocaleDateString(undefined, { month: "short", day: "numeric" }),
    }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">{spider.name}</h1>
        <p className="mt-1 font-mono text-xs text-[var(--text-muted)]">{spider.target_url}</p>
      </div>

      <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-1)] p-4">
        <div className="mb-3 text-sm font-medium">
          Items scraped per run
          <span className="ml-2 font-normal text-[var(--text-muted)]">
            (flagged bars = selector drift &gt;10%)
          </span>
        </div>
        <ResponsiveContainer width="100%" height={220}>
          <BarChart data={chartData} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}>
            <CartesianGrid stroke="var(--gridline)" vertical={false} />
            <XAxis
              dataKey="label"
              tick={{ fill: "var(--text-muted)", fontSize: 12 }}
              axisLine={{ stroke: "var(--baseline)" }}
              tickLine={false}
            />
            <YAxis
              tick={{ fill: "var(--text-muted)", fontSize: 12 }}
              axisLine={false}
              tickLine={false}
              width={32}
            />
            <Tooltip content={<ChartTooltip />} cursor={{ fill: "var(--border)" }} />
            <Bar dataKey="items_scraped" radius={[4, 4, 0, 0]} maxBarSize={36}>
              {chartData.map((entry) => (
                <Cell
                  key={entry.id}
                  fill={entry.drift_warning ? "var(--status-warning)" : "var(--series-1)"}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-1)]">
        <div className="border-b border-[var(--border)] px-4 py-3 text-sm font-medium">
          Recent Runs
        </div>
        <ul className="divide-y divide-[var(--border)]">
          {runs.map((run) => {
            const isExpanded = expandedId === run.id;
            return (
              <li key={run.id}>
                <button
                  type="button"
                  onClick={() => setExpandedId(isExpanded ? null : run.id)}
                  className="flex w-full items-center justify-between px-4 py-3 text-left text-sm hover:bg-[var(--border)]/40"
                >
                  <div className="flex items-center gap-3">
                    <StatusBadge status={run.status} />
                    <span className="tabular-nums text-[var(--text-secondary)]">
                      {new Date(run.started_at).toLocaleString()}
                    </span>
                    {run.drift_warning && (
                      <span className="text-xs font-medium" style={{ color: "var(--status-warning)" }}>
                        ⚠ drift
                      </span>
                    )}
                  </div>
                  <span className="tabular-nums text-[var(--text-muted)]">
                    {run.items_scraped} items · {run.items_invalid} invalid
                  </span>
                </button>
                {isExpanded && (
                  <div className="border-t border-[var(--border)] bg-[var(--plane)] px-4 py-3 text-xs">
                    <dl className="grid grid-cols-2 gap-2 md:grid-cols-4">
                      <div>
                        <dt className="text-[var(--text-muted)]">Finished</dt>
                        <dd className="tabular-nums">
                          {run.finished_at ? new Date(run.finished_at).toLocaleString() : "—"}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-[var(--text-muted)]">Items invalid</dt>
                        <dd className="tabular-nums">{run.items_invalid}</dd>
                      </div>
                      <div>
                        <dt className="text-[var(--text-muted)]">Fallback selector uses</dt>
                        <dd className="tabular-nums">{run.fallback_selector_used_count}</dd>
                      </div>
                      <div>
                        <dt className="text-[var(--text-muted)]">Run ID</dt>
                        <dd className="tabular-nums">{run.id}</dd>
                      </div>
                    </dl>
                    {run.error_message && (
                      <div className="mt-3">
                        <dt className="text-[var(--text-muted)]">Error</dt>
                        <dd className="mt-1 rounded border border-[var(--border)] bg-[var(--surface-1)] p-2 font-mono text-[var(--status-critical)]">
                          {run.error_message}
                        </dd>
                      </div>
                    )}
                  </div>
                )}
              </li>
            );
          })}
          {runs.length === 0 && (
            <li className="px-4 py-6 text-center text-[var(--text-muted)]">No runs yet.</li>
          )}
        </ul>
      </div>
    </div>
  );
}
