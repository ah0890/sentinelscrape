const STATUS_STYLES = {
  success: { color: "var(--status-good)", label: "Success" },
  partial: { color: "var(--status-warning)", label: "Partial" },
  failed: { color: "var(--status-critical)", label: "Failed" },
  running: { color: "var(--series-1)", label: "Running" },
};

export default function StatusBadge({ status }) {
  const style = STATUS_STYLES[status] || { color: "var(--text-muted)", label: status };
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border)] px-2 py-0.5 text-xs font-medium"
      style={{ color: style.color }}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ background: style.color }} />
      {style.label}
    </span>
  );
}
