import Link from "next/link";
import { LayoutDashboard, Upload, Table2, Activity } from "lucide-react";
import { cn } from "../lib/utils";

const links = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/upload", label: "Upload", icon: Upload },
  { href: "/reviews", label: "Reviews", icon: Table2 },
];

export function Sidebar({ active }: { active: string }) {
  return (
    <aside className="flex w-60 shrink-0 flex-col gap-1 border-r bg-card p-4">
      <div className="mb-4 flex items-center gap-2 px-2">
        <span className="flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
          <Activity className="size-4" />
        </span>
        <div>
          <p className="text-sm font-semibold leading-none">Review Intelligence</p>
          <p className="mt-1 text-xs text-muted-foreground">sentiment × topics</p>
        </div>
      </div>
      {links.map((l) => (
        <Link
          key={l.href}
          href={l.href}
          className={cn(
            "flex items-center gap-2 rounded-md px-3 py-2 text-sm transition-colors hover:bg-accent",
            active === l.href ? "bg-accent font-medium" : "text-muted-foreground"
          )}
        >
          <l.icon className="size-4" /> {l.label}
        </Link>
      ))}
      <div className="mt-auto rounded-md bg-muted p-3 text-xs text-muted-foreground">
        No paid LLM in the critical path. Aggregates are precomputed, not per-request.
      </div>
    </aside>
  );
}

export function PageShell({ active, title, description, children }: { active: string; title: string; description?: string; children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen">
      <Sidebar active={active} />
      <main className="mx-auto w-full max-w-5xl flex-1 p-8">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {description && <p className="mt-1 text-sm text-muted-foreground">{description}</p>}
        <div className="mt-6">{children}</div>
      </main>
    </div>
  );
}

export function EmptyState({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed p-12 text-center">
      <p className="font-medium">{title}</p>
      {hint && <p className="text-sm text-muted-foreground">{hint}</p>}
    </div>
  );
}

export function ErrorState({ message }: { message: string }) {
  return (
    <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
      {message}
    </div>
  );
}
