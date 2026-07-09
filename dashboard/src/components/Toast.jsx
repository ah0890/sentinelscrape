const TONE_COLORS = {
  info: "var(--series-1)",
  success: "var(--status-good)",
  error: "var(--status-critical)",
};

export default function Toast({ toast }) {
  if (!toast) return null;
  const color = TONE_COLORS[toast.tone] || TONE_COLORS.info;

  return (
    <div className="fixed bottom-6 right-6 z-50 flex items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface-1)] px-4 py-3 text-sm shadow-lg">
      <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: color }} />
      <span className="text-[var(--text-primary)]">{toast.message}</span>
    </div>
  );
}
