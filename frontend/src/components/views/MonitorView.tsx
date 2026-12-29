"use client";

import { useEffect, useState } from "react";
import { Activity, CheckCircle2, AlertTriangle, PauseCircle, Play, RefreshCw, Loader2, Server, ExternalLink } from "lucide-react";
import { apiFetch } from "@/lib/api";

export default function MonitorView() {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [runningTest, setRunningTest] = useState(false);
  const [trace, setTrace] = useState<any>(null);
  const [error, setError] = useState("");

  async function load() {
    setLoading(true);
    try {
      const res = await apiFetch("/api/automation/monitor");
      setData(res);
      setError("");
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function runSandboxTest() {
    setRunningTest(true);
    setTrace(null);
    setError("");
    try {
      const job = await apiFetch("/api/automation/seed-test-job", { method: "POST" });
      const res = await apiFetch("/api/applications/apply-now", {
        method: "POST",
        body: JSON.stringify({ job_id: job.id }),
      });
      setTrace({ ...res, job });
      await load();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setRunningTest(false);
    }
  }

  const m = data?.metrics || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Automation Monitor</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time status of the form automation engine, background scheduler, database metrics, and verified activity log.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <a href="/test-apply" target="_blank" rel="noreferrer" className="btn-secondary">
            <ExternalLink className="h-4 w-4" /> Open Test Portal
          </a>
          <button onClick={load} className="btn-secondary">
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} /> Refresh
          </button>
          <button onClick={runSandboxTest} disabled={runningTest} className="btn-primary">
            {runningTest ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            {runningTest ? "Running Automation..." : "Run Controlled Test Apply"}
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700 dark:bg-rose-950/40 dark:border-rose-900 dark:text-rose-300">
          {error}
        </div>
      )}

      {/* Live Engine Cards */}
      {data && (
        <div className="grid md:grid-cols-3 gap-4">
          <div className="card p-4 space-y-1">
            <div className="text-xs text-slate-500 flex items-center gap-1.5"><Activity className="h-3.5 w-3.5 text-emerald-600" /> Automation Engine</div>
            <div className="font-semibold capitalize">{data.engine_status}</div>
            <div className="text-[11px] text-slate-500">Mode: {data.active_engine}</div>
          </div>
          <div className="card p-4 space-y-1">
            <div className="text-xs text-slate-500 flex items-center gap-1.5"><Server className="h-3.5 w-3.5 text-indigo-600" /> Background Worker</div>
            <div className="font-semibold">{data.worker_status.replace(/_/g, " ")}</div>
            <div className="text-[11px] text-slate-500">Daily Target: {data.daily_target}/day</div>
          </div>
          <div className="card p-4 space-y-1">
            <div className="text-xs text-slate-500">Playwright Browser Status</div>
            <div className="font-semibold">{data.playwright?.installed ? "Installed" : "Not Bundled (HTTP Engine Active)"}</div>
            <div className="text-[11px] text-slate-500">{data.playwright?.note}</div>
          </div>
        </div>
      )}

      {/* Live Metrics */}
      {data && (
        <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
          {[
            ["Discovered", m.jobs_discovered ?? 0],
            ["Matching", m.matching_jobs ?? 0],
            ["In Progress", m.in_progress ?? 0],
            ["Submitted", m.submitted ?? 0],
            ["Manual Action", m.manual_action_required ?? 0],
            ["Failed", m.failed ?? 0],
          ].map(([label, val]) => (
            <div key={String(label)} className="card p-3.5">
              <div className="text-[11px] text-slate-500">{label}</div>
              <div className="text-xl font-bold mt-0.5">{val}</div>
            </div>
          ))}
        </div>
      )}

      {data && (
        <div className="card p-4 text-xs text-slate-600 dark:text-slate-300 space-y-1">
          <div>
            <strong>Last Execution:</strong> {data.last_execution ? new Date(data.last_execution).toLocaleString() : "None yet"} &nbsp;|&nbsp;
            <strong>Next Scheduled:</strong> {data.next_scheduled_execution ? new Date(data.next_scheduled_execution).toLocaleString() : "Scheduler paused"}
          </div>
          <div className="text-slate-500">{data.deployment_note}</div>
        </div>
      )}

      {/* Controlled Test Trace Output */}
      {trace && (
        <div className="card p-5 space-y-3 border-indigo-200 dark:border-indigo-900">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="font-semibold text-sm">Live Automation Execution Trace — {trace.job?.job_title}</h3>
              <p className="text-xs text-slate-500">{trace.message}</p>
            </div>
            <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
              trace.outcome === "submitted"
                ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                : trace.outcome === "manual_action_required" || trace.outcome === "already_submitted"
                ? "bg-amber-50 text-amber-700 border border-amber-200"
                : "bg-rose-50 text-rose-700 border border-rose-200"
            }`}>
              {trace.outcome.replace(/_/g, " ")} {trace.confirmation_ref ? `(${trace.confirmation_ref})` : ""}
            </span>
          </div>
          <div className="divide-y divide-slate-100 dark:divide-slate-800 text-xs">
            {(trace.steps || []).map((s: any, i: number) => (
              <div key={i} className="py-2 flex items-start gap-2.5">
                {s.status === "passed" && <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />}
                {s.status === "paused" && <PauseCircle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />}
                {s.status === "failed" && <AlertTriangle className="h-4 w-4 text-rose-600 shrink-0 mt-0.5" />}
                <div className="flex-1">
                  <span className="text-slate-400 mr-2 font-mono">{s.timestamp}</span>
                  <strong className="mr-1.5">{s.step}:</strong>
                  <span className="text-slate-600 dark:text-slate-300">{s.detail}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Persistent Automation Task Queue */}
      <div className="card overflow-hidden">
        <div className="p-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <span className="font-semibold text-sm">Persistent Automation Task Queue</span>
          <span className="text-xs text-slate-500">Total retries: <strong>{m.total_retries ?? 0}</strong></span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800/50 text-left uppercase text-slate-500">
              <tr>
                <th className="px-4 py-2.5">Task ID</th>
                <th className="px-4 py-2.5">Platform</th>
                <th className="px-4 py-2.5">Stage</th>
                <th className="px-4 py-2.5">Retries</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5">Error / Code</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {(data?.tasks || []).length === 0 ? (
                <tr><td colSpan={6} className="px-4 py-6 text-center text-slate-400">No tasks queued yet.</td></tr>
              ) : (
                data.tasks.map((t: any) => (
                  <tr key={t.task_id}>
                    <td className="px-4 py-2 font-mono">{t.task_id}</td>
                    <td className="px-4 py-2">{t.platform}</td>
                    <td className="px-4 py-2">{t.current_stage}</td>
                    <td className="px-4 py-2">{t.retry_count}</td>
                    <td className="px-4 py-2 capitalize font-medium">{t.final_status.replace(/_/g, " ")}</td>
                    <td className="px-4 py-2 text-slate-500">{t.error_code || "—"}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Real Chronological Activity Log */}
      <div className="card overflow-hidden">
        <div className="p-4 border-b border-slate-200 dark:border-slate-800 font-semibold text-sm">
          Real-Time System Activity Log
        </div>
        <div className="max-h-96 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800 text-xs">
          {(data?.activity_log || []).length === 0 ? (
            <div className="p-6 text-center text-slate-400">No real events recorded yet. Run discovery or the controlled test apply above.</div>
          ) : (
            data.activity_log.map((l: any) => (
              <div key={l.id} className="px-4 py-2.5 flex items-start justify-between gap-4">
                <div>
                  <span className="font-mono text-slate-400 mr-2">{l.timestamp ? new Date(l.timestamp).toLocaleTimeString() : ""}</span>
                  <span className="uppercase font-semibold text-indigo-600 dark:text-indigo-400 mr-2">[{l.category}]</span>
                  <span className="font-medium">{l.action}</span>
                  {l.details?.company && <span className="text-slate-500 ml-1.5">— {l.details.company}</span>}
                  {l.details?.confirmation_ref && <span className="text-emerald-600 ml-1.5 font-mono">({l.details.confirmation_ref})</span>}
                  {l.details?.error_code && <span className="text-amber-600 ml-1.5">[{l.details.error_code}]</span>}
                </div>
                <span className={`uppercase text-[10px] font-semibold ${l.level === "error" ? "text-rose-600" : l.level === "warning" ? "text-amber-600" : "text-slate-400"}`}>
                  {l.level}
                </span>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
