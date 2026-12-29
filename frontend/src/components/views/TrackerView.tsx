"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, ExternalLink, Search, Download, RefreshCw, AlertCircle } from "lucide-react";
import { apiFetch, downloadExcelFile } from "@/lib/api";

const STATUSES = [
  "Applied",
  "Under Review",
  "Shortlisted",
  "Interview Scheduled",
  "Rejected",
  "Offer Received",
  "Withdrawn",
  "Application Failed",
];

export default function TrackerView() {
  const [items, setItems] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [msg, setMsg] = useState("");
  const [isError, setIsError] = useState(false);

  async function load() {
    try {
      const qs = new URLSearchParams();
      if (search) qs.set("search", search);
      if (statusFilter) qs.set("status", statusFilter);
      const res = await apiFetch(`/api/applications?${qs.toString()}`);
      setItems(res.items || []);
    } catch (err: any) {
      setIsError(true);
      setMsg(`Failed to load applications: ${err.message}`);
    }
  }

  useEffect(() => {
    load();
  }, [statusFilter]);

  async function updateStatus(id: number, status: string) {
    setMsg("");
    setIsError(false);
    try {
      await apiFetch(`/api/applications/${id}`, { method: "PUT", body: JSON.stringify({ status }) });
      setMsg(`Updated status to '${status}'. Excel tracker synchronized.`);
      await load();
    } catch (err: any) {
      setIsError(true);
      setMsg(`Status update failed: ${err.message}`);
    }
  }

  async function retryReadiness(id: number) {
    setMsg("");
    setIsError(false);
    try {
      const res = await apiFetch(`/api/applications/${id}/retry`, { method: "POST" });
      setIsError(res.missing_fields?.length > 0);
      setMsg(res.message || "Re-checked profile readiness.");
      await load();
    } catch (err: any) {
      setIsError(true);
      setMsg(`Retry failed: ${err.message}`);
    }
  }

  async function confirmSubmitted(id: number) {
    const ref = window.prompt("Optional confirmation ID / email subject (leave blank to generate verification timestamp):");
    if (ref === null) return; // user cancelled prompt
    setMsg("");
    setIsError(false);
    try {
      const res = await apiFetch(`/api/applications/${id}/confirm`, {
        method: "POST",
        body: JSON.stringify({
          confirmation_ref: ref.trim(),
          notes: ref.trim() ? `Confirmed submitted by user (Ref: ${ref.trim()}).` : "Confirmed submitted by user.",
        }),
      });
      setMsg(res.message || "Confirmed as Applied and synced to Excel tracker.");
      await load();
    } catch (err: any) {
      setIsError(true);
      setMsg(`Cannot confirm submission: ${err.message}`);
    }
  }

  async function handleDownload() {
    setIsError(false);
    try {
      await downloadExcelFile();
    } catch (err: any) {
      setIsError(true);
      setMsg(`Excel download failed: ${err.message}`);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Application Tracker</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Authoritative database history — only verified/confirmed applications sync to AI_JobApply_Tracker.xlsx.
          </p>
        </div>
        <button onClick={handleDownload} className="btn-primary">
          <Download className="h-4 w-4" />
          Download Excel (.xlsx)
        </button>
      </div>

      {msg && (
        <div
          className={`rounded-lg border px-4 py-2.5 text-sm flex items-start gap-2 ${
            isError
              ? "border-rose-200 bg-rose-50 text-rose-700 dark:bg-rose-950/40 dark:border-rose-900 dark:text-rose-300"
              : "border-emerald-200 bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:border-emerald-900 dark:text-emerald-300"
          }`}
        >
          {isError && <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />}
          <span>{msg}</span>
        </div>
      )}

      <div className="card p-4 flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="h-4 w-4 absolute left-3 top-2.5 text-slate-400" />
          <input
            className="input pl-9"
            placeholder="Filter by company or job role..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && load()}
          />
        </div>
        <select className="input w-48" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All Statuses</option>
          {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <button onClick={load} className="btn-secondary">Filter</button>
      </div>

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800/50 text-left text-xs uppercase text-slate-500">
              <tr>
                <th className="px-3 py-3">#</th>
                <th className="px-3 py-3">Company</th>
                <th className="px-3 py-3">Role</th>
                <th className="px-3 py-3">Portal</th>
                <th className="px-3 py-3">Date / Time</th>
                <th className="px-3 py-3">State / Notes</th>
                <th className="px-3 py-3">Status</th>
                <th className="px-3 py-3">Resume</th>
                <th className="px-3 py-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {items.length === 0 ? (
                <tr><td colSpan={9} className="px-4 py-8 text-center text-slate-400">No applications tracked yet.</td></tr>
              ) : (
                items.map((a) => (
                  <tr key={a.id} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/30">
                    <td className="px-3 py-3 text-slate-500">{a.serial_number}</td>
                    <td className="px-3 py-3 font-medium">{a.company_name}</td>
                    <td className="px-3 py-3">{a.job_role}</td>
                    <td className="px-3 py-3 text-slate-500">{a.portal}</td>
                    <td className="px-3 py-3 text-xs text-slate-500 whitespace-nowrap">{a.applied_date}<br />{a.applied_time}</td>
                    <td className="px-3 py-3 text-xs max-w-[260px]">
                      <div className="font-medium capitalize">{a.automation_state.replace(/_/g, " ")}</div>
                      {a.missing_fields?.length > 0 && (
                        <div className="text-amber-600 dark:text-amber-400 mt-0.5">
                          Missing: {a.missing_fields.join(", ")}
                        </div>
                      )}
                      {a.synced_to_excel && (
                        <div className="text-emerald-600 dark:text-emerald-400 text-[10px] mt-0.5">Synced to Excel</div>
                      )}
                    </td>
                    <td className="px-3 py-3">
                      <select
                        className="input py-1 text-xs w-40"
                        value={a.status}
                        onChange={(e) => updateStatus(a.id, e.target.value)}
                      >
                        {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
                      </select>
                    </td>
                    <td className="px-3 py-3 text-xs text-slate-500">{a.resume_used_label}</td>
                    <td className="px-3 py-3">
                      <div className="flex flex-wrap items-center gap-2">
                        {a.application_url && (
                          <a href={a.application_url} target="_blank" rel="noreferrer" className="text-indigo-600 hover:underline text-xs inline-flex items-center gap-1">
                            <ExternalLink className="h-3.5 w-3.5" /> Open
                          </a>
                        )}
                        {a.missing_fields?.length > 0 && (
                          <button onClick={() => retryReadiness(a.id)} className="text-amber-600 hover:text-amber-700 text-xs inline-flex items-center gap-1 font-medium whitespace-nowrap">
                            <RefreshCw className="h-3.5 w-3.5" /> Retry
                          </button>
                        )}
                        {a.automation_state !== "submitted" && (
                          <button onClick={() => confirmSubmitted(a.id)} className="text-emerald-600 hover:text-emerald-700 text-xs inline-flex items-center gap-1 font-medium whitespace-nowrap">
                            <CheckCircle2 className="h-3.5 w-3.5" /> Confirm Sent
                          </button>
                        )}
                      </div>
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
