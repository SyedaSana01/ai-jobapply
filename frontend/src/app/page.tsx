"use client";

import { useEffect, useState } from "react";
import {
  LayoutDashboard,
  Search,
  SlidersHorizontal,
  Globe,
  Bot,
  FileText,
  ClipboardList,
  FileSpreadsheet,
  Bell,
  Settings,
  Sun,
  Moon,
  LogOut,
  Briefcase,
  Menu,
  X,
  Activity,
} from "lucide-react";
import { apiFetch, clearToken, getToken } from "@/lib/api";
import AuthGate from "@/components/AuthGate";
import DashboardView from "@/components/views/DashboardView";
import DiscoveryView from "@/components/views/DiscoveryView";
import PreferencesView from "@/components/views/PreferencesView";
import PortalsView from "@/components/views/PortalsView";
import AutomationView from "@/components/views/AutomationView";
import MonitorView from "@/components/views/MonitorView";
import ResumesView from "@/components/views/ResumesView";
import TrackerView from "@/components/views/TrackerView";
import ExcelView from "@/components/views/ExcelView";
import NotificationsView from "@/components/views/NotificationsView";
import SettingsView from "@/components/views/SettingsView";

const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "discovery", label: "Job Discovery", icon: Search },
  { id: "preferences", label: "Job Preferences", icon: SlidersHorizontal },
  { id: "portals", label: "Job Portals", icon: Globe },
  { id: "automation", label: "Application Automation", icon: Bot },
  { id: "monitor", label: "Automation Monitor", icon: Activity },
  { id: "resumes", label: "Resume Manager", icon: FileText },
  { id: "tracker", label: "Application Tracker", icon: ClipboardList },
  { id: "excel", label: "Excel Reports", icon: FileSpreadsheet },
  { id: "notifications", label: "Notifications", icon: Bell },
  { id: "settings", label: "Settings", icon: Settings },
];

export default function HomePage() {
  const [user, setUser] = useState<any>(null);
  const [checking, setChecking] = useState(true);
  const [tab, setTab] = useState("dashboard");
  const [dark, setDark] = useState(false);
  const [unread, setUnread] = useState(0);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const savedTheme = window.localStorage.getItem("ai_jobapply_theme");
    if (savedTheme === "dark") {
      setDark(true);
      document.documentElement.classList.add("dark");
    }
    const token = getToken();
    if (!token) {
      setChecking(false);
      return;
    }
    apiFetch("/api/auth/me")
      .then((u) => {
        setUser(u);
        return apiFetch("/api/notifications").then((n) => setUnread(n.unread_count || 0)).catch(() => {});
      })
      .catch(() => clearToken())
      .finally(() => setChecking(false));
  }, []);

  function toggleTheme() {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    window.localStorage.setItem("ai_jobapply_theme", next ? "dark" : "light");
  }

  function logout() {
    clearToken();
    setUser(null);
  }

  async function refreshUnread() {
    try {
      const n = await apiFetch("/api/notifications");
      setUnread(n.unread_count || 0);
    } catch {
      // ignore
    }
  }

  if (checking) {
    return (
      <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">
        Loading AI JobApply...
      </div>
    );
  }

  if (!user) {
    return <AuthGate onAuthenticated={(u) => { setUser(u); refreshUnread(); }} />;
  }

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950">
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex flex-col transition-transform md:translate-x-0 md:static ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-2.5 font-semibold text-base">
            <div className="h-8 w-8 rounded-lg bg-indigo-600 text-white flex items-center justify-center">
              <Briefcase className="h-4 w-4" />
            </div>
            AI JobApply
          </div>
          <button onClick={() => setMobileOpen(false)} className="md:hidden text-slate-500">
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => {
                  setTab(item.id);
                  setMobileOpen(false);
                  if (item.id === "notifications") refreshUnread();
                }}
                className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-sm font-medium transition ${
                  active
                    ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300"
                    : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4" />
                  {item.label}
                </span>
                {item.id === "notifications" && unread > 0 && (
                  <span className="rounded-full bg-indigo-600 text-white text-[10px] px-1.5 py-0.5 font-semibold">
                    {unread}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-200 dark:border-slate-800 space-y-2">
          <div className="px-2 py-1">
            <div className="text-xs font-semibold truncate">{user.full_name}</div>
            <div className="text-[11px] text-slate-500 truncate">{user.email}</div>
          </div>
          <div className="flex gap-2">
            <button onClick={toggleTheme} className="btn-secondary flex-1 text-xs py-1.5">
              {dark ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
              {dark ? "Light" : "Dark"}
            </button>
            <button onClick={logout} className="btn-secondary text-xs py-1.5" title="Sign Out">
              <LogOut className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 md:hidden border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-4 flex items-center justify-between">
          <button onClick={() => setMobileOpen(true)} className="text-slate-600 dark:text-slate-300">
            <Menu className="h-5 w-5" />
          </button>
          <span className="font-semibold text-sm">AI JobApply</span>
          <button onClick={toggleTheme} className="text-slate-600 dark:text-slate-300">
            {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </header>

        <main className="flex-1 p-5 md:p-8 max-w-7xl w-full mx-auto">
          {tab === "dashboard" && <DashboardView onNavigate={setTab} />}
          {tab === "discovery" && <DiscoveryView onNavigate={setTab} onApplied={refreshUnread} />}
          {tab === "preferences" && <PreferencesView />}
          {tab === "portals" && <PortalsView />}
          {tab === "automation" && <AutomationView />}
          {tab === "monitor" && <MonitorView />}
          {tab === "resumes" && <ResumesView />}
          {tab === "tracker" && <TrackerView />}
          {tab === "excel" && <ExcelView />}
          {tab === "notifications" && <NotificationsView onReadChange={refreshUnread} />}
          {tab === "settings" && <SettingsView onUserUpdated={setUser} />}
        </main>
      </div>
    </div>
  );
}
