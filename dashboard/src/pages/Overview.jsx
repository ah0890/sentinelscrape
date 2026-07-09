import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import StatCard from "../components/StatCard.jsx";
import StatusBadge from "../components/StatusBadge.jsx";

export default function Overview() {
  const [stats, setStats] = useState(null);
  const [recentRuns, setRecentRuns] = useState([]);
  const [spidersById, setSpidersById] = useState({});
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const [overview, spiders] = await Promise.all([api.statsOverview(), api.listSpiders()]);
        if (cancelled) return;
        setStats(overview);

        const byId = Object.fromEntries(spiders.map((s) => [s.id, s]));
        setSpidersById(byId);

        const runsPerSpider = await Promise.all(
          spiders.map((s) => api.listSpiderRuns(s.id, { page: 1, pageSize: 5 })),
        );
        if (cancelled) return;

        const merged = runsPerSpider
          .flatMap((r) => r.items)
          .sort((a, b) => new Date(b.started_at) - new Date(a.started_at))
          .slice(0, 8);
        setRecentRuns(merged);
      } catch (err) {
        if (!cancelled) setError(err.message);
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, []);

  if (error) {
    return <div className="text-sm text-[var(--status-critical)]">Failed to load: {error}</div>;
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold tracking-tight">Overview</h1>

      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <StatCard label="Total Items" value={stats ? stats.total_items.toLocaleString() : "—"} />
        <StatCard label="Active Spiders" value={stats ? stats.active_spider_count : "—"} />
        <StatCard
          label="Success Rate (7d)"
          value={stats ? `${stats.success_rate_7d}%` : "—"}
          accent="var(--status-good)"
        />
        <StatCard
          label="Drift Warnings"
          value={stats ? stats.drift_warning_count : "—"}
          accent={stats && stats.drift_warning_count > 0 ? "var(--status-warning)" : undefined}
          sublabel="fallback selectors used on >10% of a run"
        />
      </div>

      <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-1)]">
        <div className="border-b border-[var(--border)] px-4 py-3 text-sm font-medium">
          Recent Runs
        </div>
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-xs uppercase tracking-wide text-[var(--text-muted)]">
              <th className="px-4 py-2 font-medium">Spider</th>
              <th className="px-4 py-2 font-medium">Status</th>
              <th className="px-4 py-2 font-medium">Started</th>
              <th className="px-4 py-2 font-medium">Items</th>
              <th className="px-4 py-2 font-medium">Drift</th>
            </tr>
          </thead>
          <tbody>
            {recentRuns.map((run) => (
              <tr key={run.id} className="border-t border-[var(--border)]">
                <td className="px-4 py-2">
                  <Link
                    to={`/spiders/${run.spider_id}`}
                    className="text-[var(--series-1)] hover:underline"
                  >
                    {spidersById[run.spider_id]?.name || `#${run.spider_id}`}
                  </Link>
                </td>
                <td className="px-4 py-2">
                  <StatusBadge status={run.status} />
                </td>
                <td className="tabular-nums px-4 py-2 text-[var(--text-secondary)]">
                  {new Date(run.started_at).toLocaleString()}
                </td>
                <td className="tabular-nums px-4 py-2">{run.items_scraped}</td>
                <td className="px-4 py-2">
                  {run.drift_warning && (
                    <span className="text-xs font-medium" style={{ color: "var(--status-warning)" }}>
                      ⚠ drift
                    </span>
                  )}
                </td>
              </tr>
            ))}
            {recentRuns.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-[var(--text-muted)]">
                  No runs yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
