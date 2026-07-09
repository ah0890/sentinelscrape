import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import StatusBadge from "../components/StatusBadge.jsx";
import Toast from "../components/Toast.jsx";
import { useToast } from "../useToast.js";

export default function Spiders() {
  const [spiders, setSpiders] = useState([]);
  const [latestRuns, setLatestRuns] = useState({});
  const [runningIds, setRunningIds] = useState(new Set());
  const { toast, showToast } = useToast();

  async function loadSpiders() {
    const list = await api.listSpiders();
    setSpiders(list);

    const runs = await Promise.all(
      list.map((s) => api.listSpiderRuns(s.id, { page: 1, pageSize: 1 })),
    );
    const byId = {};
    list.forEach((s, i) => {
      byId[s.id] = runs[i].items[0] || null;
    });
    setLatestRuns(byId);
  }

  useEffect(() => {
    loadSpiders();
  }, []);

  async function handleRun(spider) {
    setRunningIds((prev) => new Set(prev).add(spider.id));
    try {
      await api.runSpider(spider.id);
      showToast(`${spider.name} run triggered`, "success");
      setTimeout(loadSpiders, 2000);
    } catch (err) {
      showToast(`Failed to trigger ${spider.name}: ${err.message}`, "error");
    } finally {
      setRunningIds((prev) => {
        const next = new Set(prev);
        next.delete(spider.id);
        return next;
      });
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold tracking-tight">Spiders</h1>

      <div className="overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--surface-1)]">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-xs uppercase tracking-wide text-[var(--text-muted)]">
              <th className="px-4 py-2 font-medium">Name</th>
              <th className="px-4 py-2 font-medium">Status</th>
              <th className="px-4 py-2 font-medium">Last Run</th>
              <th className="px-4 py-2 font-medium">Target</th>
              <th className="px-4 py-2 font-medium" />
            </tr>
          </thead>
          <tbody>
            {spiders.map((spider) => {
              const lastRun = latestRuns[spider.id];
              return (
                <tr key={spider.id} className="border-t border-[var(--border)]">
                  <td className="px-4 py-2">
                    <Link
                      to={`/spiders/${spider.id}`}
                      className="font-medium text-[var(--series-1)] hover:underline"
                    >
                      {spider.name}
                    </Link>
                  </td>
                  <td className="px-4 py-2">
                    {lastRun ? <StatusBadge status={lastRun.status} /> : "—"}
                  </td>
                  <td className="tabular-nums px-4 py-2 text-[var(--text-secondary)]">
                    {lastRun ? new Date(lastRun.started_at).toLocaleString() : "Never run"}
                  </td>
                  <td className="px-4 py-2 font-mono text-xs text-[var(--text-muted)]">
                    {spider.target_url}
                  </td>
                  <td className="px-4 py-2 text-right">
                    <button
                      type="button"
                      disabled={runningIds.has(spider.id)}
                      onClick={() => handleRun(spider)}
                      className="rounded border border-[var(--border)] px-3 py-1 text-xs font-medium hover:bg-[var(--border)] disabled:opacity-50"
                    >
                      {runningIds.has(spider.id) ? "Triggering…" : "Run Now"}
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <Toast toast={toast} />
    </div>
  );
}
