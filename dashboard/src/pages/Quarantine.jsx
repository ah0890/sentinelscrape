import { useEffect, useState } from "react";
import { api } from "../api.js";
import Pagination from "../components/Pagination.jsx";

const PAGE_SIZE = 15;

function ErrorBadge({ error }) {
  return (
    <span
      className="inline-block rounded border px-1.5 py-0.5 font-mono text-[11px]"
      style={{ borderColor: "var(--status-critical)", color: "var(--status-critical)" }}
    >
      {error}
    </span>
  );
}

export default function Quarantine() {
  const [spiders, setSpiders] = useState([]);
  const [spiderId, setSpiderId] = useState("");
  const [page, setPage] = useState(1);
  const [result, setResult] = useState({ items: [], total: 0 });

  useEffect(() => {
    api.listSpiders().then(setSpiders);
  }, []);

  useEffect(() => {
    api.listQuarantine({ spiderId: spiderId || undefined, page, pageSize: PAGE_SIZE }).then(setResult);
  }, [spiderId, page]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Quarantine</h1>
        <p className="mt-1 text-sm text-[var(--text-secondary)]">
          Items that failed validation before ever reaching the <code>items</code> table.
        </p>
      </div>

      <select
        value={spiderId}
        onChange={(e) => {
          setSpiderId(e.target.value);
          setPage(1);
        }}
        className="rounded border border-[var(--border)] bg-[var(--surface-1)] px-3 py-1.5 text-sm outline-none focus:border-[var(--series-1)]"
      >
        <option value="">All spiders</option>
        {spiders.map((s) => (
          <option key={s.id} value={s.id}>
            {s.name}
          </option>
        ))}
      </select>

      <div className="overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--surface-1)]">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs uppercase tracking-wide text-[var(--text-muted)]">
                <th className="px-4 py-2 font-medium">Raw name</th>
                <th className="px-4 py-2 font-medium">Validation errors</th>
                <th className="px-4 py-2 font-medium">Quarantined</th>
              </tr>
            </thead>
            <tbody>
              {result.items.map((row) => (
                <tr key={row.id} className="border-t border-[var(--border)] align-top">
                  <td className="max-w-xs truncate px-4 py-2" title={row.raw_data?.name}>
                    {row.raw_data?.name || <span className="text-[var(--text-muted)]">—</span>}
                  </td>
                  <td className="px-4 py-2">
                    <div className="flex flex-wrap gap-1">
                      {row.validation_errors.map((err, i) => (
                        <ErrorBadge key={i} error={err} />
                      ))}
                    </div>
                  </td>
                  <td className="tabular-nums px-4 py-2 text-[var(--text-muted)]">
                    {new Date(row.created_at).toLocaleString()}
                  </td>
                </tr>
              ))}
              {result.items.length === 0 && (
                <tr>
                  <td colSpan={3} className="px-4 py-6 text-center text-[var(--text-muted)]">
                    Nothing in quarantine.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <Pagination page={page} pageSize={PAGE_SIZE} total={result.total} onPageChange={setPage} />
      </div>
    </div>
  );
}
