"use client";

import { useEffect, useState } from "react";
import {
  Briefcase,
  CheckCircle2,
  Clock,
  AlertTriangle,
  Sparkles,
  Award,
  CalendarCheck,
  TrendingUp,
  Search,
  RefreshCw,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  AreaChart,
  Area,
} from "recharts";
import { apiFetch } from "@/lib/api";

interface Props {
  onNavigate: (tab: string) => void;
}

const STATUS_BADGE: Record<string, string> = {
  Applied: "bg-blue-50 text-blue-700 border-blue-200 dark:bg-blue-950/50 dark:text-blue-300 dark:border-blue-900",
  "Under Review": "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-900",
  Shortlisted: "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-900",
  "Interview Scheduled": "bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-950/50 dark:text-indigo-300 dark:border-indigo-900",
  "Offer Received": "bg-green-50 text-green-700 border-green-200 dark:bg-green-950/50 dark:text-green-300 dark:border-green-900",
  Rejected: "bg-red-50 text-red-700 border-red-200 dark:bg-red-950/50 dark:text-red-300 dark:border-red-900",
  Withdrawn: "bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700",
  "Application Failed": "bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:border-rose-900",
};

export default function DashboardView({ onNavigate }: Props) {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");

  async function load() {
    setLoading(true);
    try {
      const res = await apiFetch("/api/dashboard");
      setData(res);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  if (loading && !data) {
    return <div className="p-8 text-sm text-slate-500">Loading real-time dashboard metrics...</div>;
  }

  const k = data?.kpis || {};
  const recent = (data?.recent_applications || []).filter((r: any) =>
    !search
      ? true
      : r.company_name.toLowerCase().includes(search.toLowerCase()) ||
        r.job_role.toLowerCase().includes(search.toLowerCase()) ||
        r.portal.toLowerCase().includes(search.toLowerCase())
  );

  const cards = [
    { label: "Total Jobs Discovered", value: k.total_jobs_discovered ?? 0, icon: Search, color: "text-indigo-600 bg-indigo-50 dark:bg-indigo-950/50" },
    { label: "Relevant Matches", value: k.relevant_jobs_identified ?? 0, icon: Sparkles, color: "text-violet-600 bg-violet-50 dark:bg-violet-950/50" },
    { label: "Applications Submitted", value: k.total_applications_submitted ?? 0, icon: CheckCircle2, color: "text-emerald-600 bg-emerald-50 dark:bg-emerald-950/50" },
    { label: "Pending / Action Needed", value: k.applications_pending ?? 0, icon: Clock, color: "text-amber-600 bg-amber-50 dark:bg-amber-950/50" },
    { label: "Applications Failed", value: k.applications_failed ?? 0, icon: AlertTriangle, color: "text-rose-600 bg-rose-50 dark:bg-rose-950/50" },
    { label: "Shortlisted", value: k.shortlisted ?? 0, icon: TrendingUp, color: "text-cyan-600 bg-cyan-50 dark:bg-cyan-950/50" },
    { label: "Interviews Scheduled", value: k.interviews_scheduled ?? 0, icon: CalendarCheck, color: "text-blue-600 bg-blue-50 dark:bg-blue-950/50" },
    { label: "Offers Received", value: k.offers_received ?? 0, icon: Award, color: "text-green-600 bg-green-50 dark:bg-green-950/50" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Dashboard Overview</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Daily: <span className="font-semibold text-slate-900 dark:text-white">{k.daily_application_count ?? 0}</span> •
            Weekly: <span className="font-semibold text-slate-900 dark:text-white">{k.weekly_application_count ?? 0}</span> •
            Monthly: <span className="font-semibold text-slate-900 dark:text-white">{k.monthly_application_count ?? 0}</span> •
            Total Tracked: <span className="font-semibold text-slate-900 dark:text-white">{k.total_tracked ?? 0}</span>
          </p>
        </div>
        <div className="flex gap-2">
          <button onClick={load} className="btn-secondary">
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
          <button onClick={() => onNavigate("discovery")} className="btn-primary">
            <Briefcase className="h-4 w-4" />
            Discover Live Jobs
          </button>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.label} className="card p-4 flex items-center justify-between">
              <div>
                <div className="text-xs font-medium text-slate-500 dark:text-slate-400">{c.label}</div>
                <div className="text-2xl font-bold mt-1">{c.value}</div>
              </div>
              <div className={`h-10 w-10 rounded-lg flex items-center justify-center ${c.color}`}>
                <Icon className="h-5 w-5" />
              </div>
            </div>
          );
        })}
      </div>

      {/* Charts */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="card p-5">
          <h3 className="font-semibold text-sm mb-4">Daily Application Activity (Last 7 Days)</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data?.daily_timeline || []}>
                <defs>
                  <linearGradient id="indigoGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#6366f1" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.15} />
                <XAxis dataKey="date" fontSize={12} />
                <YAxis allowDecimals={false} fontSize={12} />
                <Tooltip />
                <Area type="monotone" dataKey="applications" stroke="#4f46e5" fill="url(#indigoGrad)" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5">
          <h3 className="font-semibold text-sm mb-4">Platform-wise Application Distribution</h3>
          {(data?.platform_distribution || []).length === 0 ? (
            <div className="h-60 flex items-center justify-center text-sm text-slate-400">
              No applications tracked yet. Discover jobs and queue your first applications.
            </div>
          ) : (
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.platform_distribution}>
                  <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.15} />
                  <XAxis dataKey="portal" fontSize={11} />
                  <YAxis allowDecimals={false} fontSize={12} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#4f46e5" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Recent Applications */}
      <div className="card overflow-hidden">
        <div className="p-4 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-3">
          <h3 className="font-semibold text-sm">Recent Applications</h3>
          <div className="flex items-center gap-2">
            <input
              type="text"
              className="input w-56 py-1.5"
              placeholder="Filter company, role, portal..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <button onClick={() => onNavigate("tracker")} className="btn-secondary text-xs py-1.5">
              View All
            </button>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800/50 text-left text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Company</th>
                <th className="px-4 py-3">Job Role</th>
                <th className="px-4 py-3">Platform</th>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {recent.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-slate-400">
                    No applications yet. Start by running Live Job Discovery.
                  </td>
                </tr>
              ) : (
                recent.map((r: any) => (
                  <tr key={r.id} className="hover:bg-slate-50/60 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-3 font-medium">{r.company_name}</td>
                    <td className="px-4 py-3">{r.job_role}</td>
                    <td className="px-4 py-3 text-slate-500">{r.portal}</td>
                    <td className="px-4 py-3 text-slate-500">{r.applied_date}</td>
                    <td className="px-4 py-3">
                      <span className={`inline-flex rounded-full border px-2.5 py-0.5 text-xs font-medium ${STATUS_BADGE[r.status] || STATUS_BADGE.Applied}`}>
                        {r.status}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
