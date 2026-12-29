"use client";

import { useEffect, useState } from "react";
import { FileSpreadsheet, Download, RefreshCw, Archive, CheckCircle2 } from "lucide-react";
import { apiFetch, downloadExcelFile } from "@/lib/api";

export default function ExcelView() {
  const [status, setStatus] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  async function load() {
    setStatus(await apiFetch("/api/excel/status"));
  }

  useEffect(() => {
    load();
  }, []);

  async function syncNow() {
    setBusy(true);
    try {
      const res = await apiFetch("/api/excel/sync", { method: "POST" });
      setMsg(`Synchronized ${res.total_rows} record(s) to ${res.filename} and refreshed daily backup.`);
      await load();
    } finally {
      setBusy(false);
    }
  }

  async function backupNow() {
    setBusy(true);
    try {
      const res = await apiFetch("/api/excel/backup", { method: "POST" });
      setMsg(`Created backup snapshot: ${res.backup_file}`);
      await load();
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Excel Reports &amp; Backups</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            One persistent .xlsx workbook continuously updated with all 15 columns, Dashboard Summary formulas, and daily backups.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={backupNow} disabled={busy} className="btn-secondary">
            <Archive className="h-4 w-4" /> Backup Now
          </button>
          <button onClick={syncNow} disabled={busy} className="btn-secondary">
            <RefreshCw className={`h-4 w-4 ${busy ? "animate-spin" : ""}`} /> Sync Now
          </button>
          <button onClick={() => downloadExcelFile()} className="btn-primary">
            <Download className="h-4 w-4" /> Download .xlsx
          </button>
        </div>
      </div>

      {msg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-700 dark:bg-emerald-950/40 dark:border-emerald-900 dark:text-emerald-300">
          {msg}
        </div>
      )}

      {status && (
        <div className="grid md:grid-cols-3 gap-4">
          <div className="card p-5 flex items-center gap-3">
            <FileSpreadsheet className="h-8 w-8 text-emerald-600" />
            <div>
              <div className="text-xs text-slate-500">Active Workbook</div>
              <div className="font-semibold text-sm">{status.filename}</div>
            </div>
          </div>
          <div className="card p-5">
            <div className="text-xs text-slate-500">Total Application Records</div>
            <div className="text-2xl font-bold mt-1">{status.total_records}</div>
          </div>
          <div className="card p-5">
            <div className="text-xs text-slate-500">Workbook Size</div>
            <div className="text-2xl font-bold mt-1">{Math.round((status.size_bytes || 0) / 1024)} KB</div>
          </div>
        </div>
      )}

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="card p-5 space-y-3">
          <h3 className="font-semibold text-sm">Daily Backup Archive</h3>
          {(status?.backups || []).length === 0 ? (
            <div className="text-sm text-slate-400">No backups created yet.</div>
          ) : (
            <ul className="divide-y divide-slate-100 dark:divide-slate-800 text-sm">
              {status.backups.map((b: any) => (
                <li key={b.filename} className="py-2.5 flex items-center justify-between">
                  <span className="font-medium">{b.filename}</span>
                  <span className="text-xs text-slate-500">{Math.round(b.size_bytes / 1024)} KB</span>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="card p-5 space-y-3">
          <h3 className="font-semibold text-sm">Recent Synchronization Logs</h3>
          {(status?.sync_logs || []).length === 0 ? (
            <div className="text-sm text-slate-400">No sync logs yet.</div>
          ) : (
            <ul className="divide-y divide-slate-100 dark:divide-slate-800 text-sm">
              {status.sync_logs.map((l: any) => (
                <li key={l.id} className="py-2.5 flex items-start justify-between gap-2">
                  <div className="flex items-start gap-2">
                    <CheckCircle2 className="h-4 w-4 text-emerald-600 mt-0.5 shrink-0" />
                    <div>
                      <div className="font-medium capitalize">{l.action.replace(/_/g, " ")} ({l.total_rows} rows)</div>
                      <div className="text-xs text-slate-500">{l.message}</div>
                    </div>
                  </div>
                  <span className="text-[11px] text-slate-400 whitespace-nowrap">
                    {l.synced_at ? new Date(l.synced_at).toLocaleTimeString() : ""}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
