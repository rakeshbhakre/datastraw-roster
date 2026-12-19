"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import Link from "next/link";
import { getToken, getUser, setToken, setUser } from "@/lib/api";
import {
  LayoutDashboard, CalendarDays, Users, Boxes, Tag, Workflow, GitMerge,
  CalendarOff, PartyPopper, ShieldCheck, AlertTriangle, BarChart3, Settings,
  LogOut, Menu, X, Shield,
} from "lucide-react";

const NAV = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { href: "/roster", label: "Roster", icon: CalendarDays },
  { href: "/employees", label: "Employees", icon: Users },
  { href: "/pods", label: "Pods", icon: Boxes },
  { href: "/brands", label: "Brands", icon: Tag },
  { href: "/processes", label: "Processes", icon: Workflow },
  { href: "/allocation", label: "Resource Allocation", icon: GitMerge },
  { href: "/leaves", label: "Leaves & Availability", icon: CalendarOff },
  { href: "/holidays", label: "Holidays", icon: PartyPopper },
  { href: "/coverage", label: "Coverage", icon: ShieldCheck },
  { href: "/conflicts", label: "Conflicts", icon: AlertTriangle },
  { href: "/reports", label: "Reports", icon: BarChart3 },
  { href: "/settings", label: "Settings", icon: Settings },
];

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [ready, setReady] = useState(false);
  const [open, setOpen] = useState(false);
  const [user, setUserState] = useState<any>(null);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    setUserState(getUser());
    setReady(true);
  }, [router]);

  useEffect(() => { setOpen(false); }, [pathname]);

  if (!ready) {
    return (
      <div className="min-h-screen flex items-center justify-center text-slate-400 text-sm">
        Loading…
      </div>
    );
  }

  function logout() {
    setToken(null);
    setUser(null);
    router.replace("/login");
  }

  const active = (href: string) =>
    pathname === href || pathname.startsWith(href + "/");

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Sidebar */}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-30 w-60 bg-navy text-slate-300 flex flex-col transform transition-transform ${
          open ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        }`}
      >
        <div className="px-4 py-4 border-b border-white/10 flex items-center gap-2">
          <Shield className="w-5 h-5 text-blue-400 shrink-0" />
          <div className="leading-tight">
            <p className="text-white text-sm font-bold">DATASTRAW</p>
            <p className="text-[11px] text-slate-400">Smart Roster</p>
          </div>
          <button className="ml-auto lg:hidden" onClick={() => setOpen(false)}>
            <X className="w-4 h-4" />
          </button>
        </div>
        <nav className="flex-1 overflow-y-auto py-3 px-2 space-y-0.5 text-sm">
          {NAV.map((item) => {
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-2.5 px-2.5 py-2 rounded-md transition-colors ${
                  active(item.href)
                    ? "bg-blue-600/90 text-white font-medium"
                    : "hover:bg-white/10 hover:text-white"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                {item.label}
              </Link>
            );
          })}
        </nav>
        <div className="px-4 py-3 border-t border-white/10 text-xs text-slate-500">
          v1.0 · CP-SAT scheduling
        </div>
      </aside>

      {open && (
        <div className="fixed inset-0 bg-slate-900/40 z-20 lg:hidden" onClick={() => setOpen(false)} />
      )}

      {/* Main */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-white border-b border-slate-200 px-4 lg:px-6 py-3 flex items-center gap-3 sticky top-0 z-10">
          <button className="lg:hidden text-slate-600" onClick={() => setOpen(true)}>
            <Menu className="w-5 h-5" />
          </button>
          <div className="text-sm text-slate-400 hidden sm:block">
            {NAV.find((n) => active(n.href))?.label || "Overview"}
          </div>
          <div className="ml-auto flex items-center gap-3">
            <div className="text-right hidden sm:block">
              <p className="text-sm font-medium text-navy leading-tight">
                {user?.full_name || "—"}
              </p>
              <p className="text-xs text-slate-500 capitalize">
                {user?.role?.replace("_", " ") || ""}
              </p>
            </div>
            <div className="w-8 h-8 rounded-full bg-accent text-white flex items-center justify-center text-xs font-bold">
              {(user?.full_name || "?").split(" ").map((s: string) => s[0]).slice(0, 2).join("")}
            </div>
            <button onClick={logout} className="btn-secondary !px-2" title="Sign out">
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </header>
        <main className="flex-1 p-4 lg:p-6 min-w-0">{children}</main>
      </div>
    </div>
  );
}
