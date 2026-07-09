export default function StatCard({ label, value, sublabel, accent }) {
  return (
    <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-1)] p-4">
      <div className="text-xs font-medium uppercase tracking-wide text-[var(--text-muted)]">
        {label}
      </div>
      <div
        className="tabular-nums mt-1 text-2xl font-semibold"
        style={accent ? { color: accent } : undefined}
      >
        {value}
      </div>
      {sublabel && <div className="mt-1 text-xs text-[var(--text-secondary)]">{sublabel}</div>}
    </div>
  );
}
