"use client";

import { useEffect, useState } from "react";
import { Bell, CheckCheck, Save } from "lucide-react";
import { apiFetch } from "@/lib/api";

export default function NotificationsView({ onReadChange }: { onReadChange?: () => void }) {
  const [data, setData] = useState<any>({ items: [], preferences: {} });
  const [msg, setMsg] = useState("");

  async function load() {
    setData(await apiFetch("/api/notifications"));
  }

  useEffect(() => {
    load();
  }, []);

  async function markAllRead() {
    await apiFetch("/api/notifications/read-all", { method: "POST" });
    await load();
    onReadChange?.();
  }

  async function savePrefs() {
    await apiFetch("/api/notifications/preferences", { method: "PUT", body: JSON.stringify(data.preferences) });
    setMsg("Notification preferences saved.");
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Notifications</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">Alerts for discoveries, applications, manual verifications, interviews, and daily summaries.</p>
        </div>
        <button onClick={markAllRead} className="btn-secondary">
          <CheckCheck className="h-4 w-4" /> Mark All Read
        </button>
      </div>

      {msg && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-700">{msg}</div>
      )}

      <div className="grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 card divide-y divide-slate-100 dark:divide-slate-800">
          {data.items.length === 0 ? (
            <div className="p-8 text-center text-sm text-slate-400">No notifications yet.</div>
          ) : (
            data.items.map((n: any) => (
              <div key={n.id} className={`p-4 flex gap-3 ${!n.is_read ? "bg-indigo-50/40 dark:bg-indigo-950/20" : ""}`}>
                <Bell className="h-4 w-4 text-indigo-600 mt-1 shrink-0" />
                <div className="flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <div className="font-medium text-sm">{n.title}</div>
                    <span className="text-[11px] text-slate-400">{n.created_at ? new Date(n.created_at).toLocaleString() : ""}</span>
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-300 mt-1">{n.message}</p>
                </div>
              </div>
            ))
          )}
        </div>

        <div className="card p-5 space-y-4 h-fit">
          <h3 className="font-semibold text-sm">Alert Preferences</h3>
          <div>
            <label className="text-xs text-slate-500">Email Address (Optional SMTP)</label>
            <input
              className="input mt-1"
              value={data.preferences.email_address || ""}
              onChange={(e) => setData({ ...data, preferences: { ...data.preferences, email_address: e.target.value } })}
            />
          </div>
          {[
            ["daily_summary_email", "Daily summary email"],
            ["on_apply_success", "Application success alerts"],
            ["on_apply_failure", "Application failure alerts"],
            ["on_interview", "Interview invitations"],
            ["on_shortlisted", "Shortlisting alerts"],
            ["on_manual_action", "Manual verification required"],
          ].map(([key, label]) => (
            <label key={key} className="flex items-center gap-2 text-sm cursor-pointer">
              <input
                type="checkbox"
                checked={!!data.preferences[key]}
                onChange={(e) => setData({ ...data, preferences: { ...data.preferences, [key]: e.target.checked } })}
              />
              {label}
            </label>
          ))}
          <button onClick={savePrefs} className="btn-primary w-full"><Save className="h-4 w-4" /> Save Preferences</button>
        </div>
      </div>
    </div>
  );
}
