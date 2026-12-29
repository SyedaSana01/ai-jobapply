"use client";

import { useEffect, useState } from "react";
import { Play, CalendarClock, Save, Loader2, ShieldCheck } from "lucide-react";
import { apiFetch } from "@/lib/api";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export default function AutomationView() {
  const [runs, setRuns] = useState<any[]>([]);
  const [sched, setSched] = useState<any>(null);
  const [batchLimit, setBatchLimit] = useState(10);
  const [minScore, setMinScore] = useState(45);
  const [running, setRunning] = useState(false);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState("");

  async function load() {
    const [r, s] = await Promise.all([apiFetch("/api/automation/runs"), apiFetch("/api/scheduler")]);
    setRuns(r);
    setSched(s);
  }

  useEffect(() => {
    load();
  }, []);

  async function runBatch() {
    setRunning(true);
    setMsg("");
    try {
      const res = await apiFetch("/api/automation/run", {
        method: "POST",
        body: JSON.stringify({ limit: batchLimit, min_score: minScore }),
      });
      setMsg(
        `Batch complete: ${res.applications_attempted} job(s) processed (${res.manual_actions} prepared for your verified submission). Excel tracker synced.`
      );
      await load();
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    } finally {
      setRunning(false);
    }
  }

  async function saveScheduler() {
    setSaving(true);
    setMsg("");
    try {
      const updated = await apiFetch("/api/scheduler", { method: "PUT", body: JSON.stringify(sched) });
      setSched(updated);
      setMsg(`Scheduler ${updated.enabled ? "enabled" : "paused"} and persisted.`);
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    } finally {
      setSaving(false);
    }
  }

  function toggleDay(day: string) {
    const arr: string[] = sched.weekdays || [];
    const next = arr.includes(day) ? arr.filter((d) => d !== day) : [...arr, day];
    setSched({ ...sched, weekdays: next });
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Application Automation &amp; Daily Scheduler</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Target up to 50 applications/day safely. Prepares verified answers &amp; resumes without fabricating data or bypassing CAPTCHA/OTP.
        </p>
      </div>

      {msg && (
        <div className="rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-3 text-sm text-indigo-800 dark:bg-indigo-950/40 dark:border-indigo-900 dark:text-indigo-200">
          {msg}
        </div>
      )}

      <div className="grid lg:grid-cols-2 gap-6">
        {/* Manual Automation Batch */}
        <div className="card p-5 space-y-4">
          <div className="flex items-center gap-2 font-semibold">
            <Play className="h-4 w-4 text-indigo-600" />
            Run Application Automation Batch
          </div>
          <div className="rounded-lg bg-slate-50 dark:bg-slate-800/60 p-3 text-xs text-slate-600 dark:text-slate-300 flex gap-2.5">
            <ShieldCheck className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
            <div>
              <strong>Compliance Guardrail Active:</strong> Jobs are matched with your approved resume and verified profile fields. Portals requiring CAPTCHA, OTP, or login are queued as <em>Manual Action Required</em> so you never violate terms or submit guessed answers.
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-slate-500">Max Jobs This Batch</label>
              <input type="number" min={1} max={50} className="input mt-1" value={batchLimit} onChange={(e) => setBatchLimit(Number(e.target.value))} />
            </div>
            <div>
              <label className="text-xs text-slate-500">Min Relevance Score</label>
              <input type="number" min={0} max={100} className="input mt-1" value={minScore} onChange={(e) => setMinScore(Number(e.target.value))} />
            </div>
          </div>
          <button onClick={runBatch} disabled={running} className="btn-primary w-full">
            {running ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            {running ? "Processing Eligible Jobs..." : "Run Automation Batch"}
          </button>
        </div>

        {/* Daily Background Scheduler */}
        {sched && (
          <div className="card p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 font-semibold">
                <CalendarClock className="h-4 w-4 text-indigo-600" />
                Automatic Daily Scheduler
              </div>
              <label className="flex items-center gap-2 text-sm font-medium cursor-pointer">
                <input type="checkbox" checked={sched.enabled} onChange={(e) => setSched({ ...sched, enabled: e.target.checked })} />
                Enabled
              </label>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs text-slate-500">Preferred Start Time (UTC)</label>
                <input type="time" className="input mt-1" value={sched.start_time} onChange={(e) => setSched({ ...sched, start_time: e.target.value })} />
              </div>
              <div>
                <label className="text-xs text-slate-500">Frequency (Hours)</label>
                <input type="number" min={1} max={168} className="input mt-1" value={sched.frequency_hours} onChange={(e) => setSched({ ...sched, frequency_hours: Number(e.target.value) })} />
              </div>
              <div>
                <label className="text-xs text-slate-500">Daily Target</label>
                <input type="number" min={1} max={200} className="input mt-1" value={sched.daily_target} onChange={(e) => setSched({ ...sched, daily_target: Number(e.target.value) })} />
              </div>
              <label className="flex items-center gap-2 text-xs self-end pb-2.5">
                <input type="checkbox" checked={sched.auto_apply} onChange={(e) => setSched({ ...sched, auto_apply: e.target.checked })} />
                Auto-queue matching jobs
              </label>
            </div>
            <div>
              <label className="text-xs text-slate-500 block mb-1.5">Active Weekdays</label>
              <div className="flex flex-wrap gap-1.5">
                {WEEKDAYS.map((day) => {
                  const active = (sched.weekdays || []).includes(day);
                  return (
                    <button
                      type="button"
                      key={day}
                      onClick={() => toggleDay(day)}
                      className={`px-2.5 py-1 rounded text-xs font-medium border transition ${
                        active ? "bg-indigo-600 text-white border-indigo-600" : "border-slate-200 dark:border-slate-700 text-slate-500"
                      }`}
                    >
                      {day}
                    </button>
                  );
                })}
              </div>
            </div>
            <div className="flex items-center justify-between pt-1">
              <div className="text-[11px] text-slate-500">
                Next run: {sched.next_run_at ? new Date(sched.next_run_at).toLocaleString() : "Paused"}
              </div>
              <button onClick={saveScheduler} disabled={saving} className="btn-secondary">
                {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
                Save Schedule
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Run History */}
      <div className="card overflow-hidden">
        <div className="p-4 border-b border-slate-200 dark:border-slate-800 font-semibold text-sm">
          Automation Run History
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800/50 text-left text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Run</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Matched</th>
                <th className="px-4 py-3">Attempted</th>
                <th className="px-4 py-3">Manual Action</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Started</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {runs.length === 0 ? (
                <tr><td colSpan={7} className="px-4 py-6 text-center text-slate-400">No automation runs executed yet.</td></tr>
              ) : (
                runs.map((r) => (
                  <tr key={r.id}>
                    <td className="px-4 py-3 font-medium">#{r.id}</td>
                    <td className="px-4 py-3 capitalize">{r.run_type}</td>
                    <td className="px-4 py-3">{r.jobs_matched}</td>
                    <td className="px-4 py-3">{r.applications_attempted}</td>
                    <td className="px-4 py-3">{r.manual_actions}</td>
                    <td className="px-4 py-3 capitalize">{r.status}</td>
                    <td className="px-4 py-3 text-slate-500 text-xs">{r.started_at ? new Date(r.started_at).toLocaleString() : ""}</td>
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
