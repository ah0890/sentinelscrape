import { useEffect, useState } from "react";
import { api } from "../api.js";
import Pagination from "../components/Pagination.jsx";

const PAGE_SIZE = 15;

function toCsv(items) {
  const headers = ["id", "spider_id", "name", "price", "currency", "availability", "rating", "source_url", "scraped_at"];
  const rows = items.map((item) => headers.map((h) => JSON.stringify(item[h] ?? "")).join(","));
  return [headers.join(","), ...rows].join("\n");
}

function downloadCsv(items) {
  const csv = toCsv(items);
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "sentinelscrape-items.csv";
  link.click();
  URL.revokeObjectURL(url);
}

export default function Items() {
  const [spiders, setSpiders] = useState([]);
  const [spiderId, setSpiderId] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [result, setResult] = useState({ items: [], total: 0 });

  useEffect(() => {
    api.listSpiders().then(setSpiders);
  }, []);

  useEffect(() => {
    const timeout = setTimeout(() => {
      setSearch(searchInput);
      setPage(1);
    }, 300);
    return () => clearTimeout(timeout);
  }, [searchInput]);

  useEffect(() => {
    api
      .listItems({ spiderId: spiderId || undefined, search: search || undefined, page, pageSize: PAGE_SIZE })
      .then(setResult);
  }, [spiderId, search, page]);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold tracking-tight">Items</h1>
        <button
          type="button"
          onClick={() => downloadCsv(result.items)}
          disabled={result.items.length === 0}
          className="rounded border border-[var(--border)] px-3 py-1.5 text-xs font-medium hover:bg-[var(--border)] disabled:opacity-40"
        >
          Export CSV (this page)
        </button>
      </div>

      <div className="flex flex-wrap gap-3">
        <input
          type="text"
          placeholder="Search by name…"
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
          className="w-64 rounded border border-[var(--border)] bg-[var(--surface-1)] px-3 py-1.5 text-sm outline-none focus:border-[var(--series-1)]"
        />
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
      </div>

      <div className="overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--surface-1)]">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs uppercase tracking-wide text-[var(--text-muted)]">
                <th className="px-4 py-2 font-medium">Name</th>
                <th className="px-4 py-2 font-medium">Price</th>
                <th className="px-4 py-2 font-medium">Availability</th>
                <th className="px-4 py-2 font-medium">Rating</th>
                <th className="px-4 py-2 font-medium">Scraped</th>
              </tr>
            </thead>
            <tbody>
              {result.items.map((item) => (
                <tr key={item.id} className="border-t border-[var(--border)]">
                  <td className="max-w-xs truncate px-4 py-2" title={item.name}>
                    {item.name}
                  </td>
                  <td className="tabular-nums px-4 py-2">
                    {item.price != null ? `${item.price.toFixed(2)} ${item.currency || ""}` : "—"}
                  </td>
                  <td className="px-4 py-2 text-[var(--text-secondary)]">
                    {item.availability || "—"}
                  </td>
                  <td className="tabular-nums px-4 py-2">{item.rating ?? "—"}</td>
                  <td className="tabular-nums px-4 py-2 text-[var(--text-muted)]">
                    {new Date(item.scraped_at).toLocaleString()}
                  </td>
                </tr>
              ))}
              {result.items.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-4 py-6 text-center text-[var(--text-muted)]">
                    No items match.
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
