import { NavLink, Outlet } from "react-router-dom";

const NAV_ITEMS = [
  { to: "/", label: "Overview", end: true },
  { to: "/spiders", label: "Spiders" },
  { to: "/items", label: "Items" },
  { to: "/quarantine", label: "Quarantine" },
];

function NavItem({ to, label, end }) {
  return (
    <NavLink
      to={to}
      end={end}
      className={({ isActive }) =>
        `block rounded px-3 py-2 text-sm font-medium transition-colors ${
          isActive
            ? "bg-[var(--series-1)]/10 text-[var(--series-1)]"
            : "text-[var(--text-secondary)] hover:bg-[var(--border)] hover:text-[var(--text-primary)]"
        }`
      }
    >
      {label}
    </NavLink>
  );
}

export default function Layout() {
  return (
    <div className="flex min-h-screen">
      <aside className="w-56 shrink-0 border-r border-[var(--border)] bg-[var(--surface-1)] p-4">
        <div className="mb-6 flex items-center gap-2 px-1">
          <div className="h-2.5 w-2.5 rounded-full bg-[var(--series-1)]" />
          <span className="font-semibold tracking-tight">SentinelScrape</span>
        </div>
        <nav className="space-y-1">
          {NAV_ITEMS.map((item) => (
            <NavItem key={item.to} {...item} />
          ))}
        </nav>
      </aside>
      <main className="min-w-0 flex-1 p-6 md:p-8">
        <Outlet />
      </main>
    </div>
  );
}
