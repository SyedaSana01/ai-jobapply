"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, Globe, KeyRound, ShieldAlert, ExternalLink } from "lucide-react";
import { apiFetch } from "@/lib/api";

export default function PortalsView() {
  const [portals, setPortals] = useState<any[]>([]);
  const [connecting, setConnecting] = useState<any>(null);
  const [feedUrl, setFeedUrl] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [email, setEmail] = useState("");
  const [consent, setConsent] = useState(true);
  const [msg, setMsg] = useState("");

  async function load() {
    setPortals(await apiFetch("/api/portals"));
  }

  useEffect(() => {
    load();
  }, []);

  async function toggleOne(key: string, enabled: boolean) {
    await apiFetch(`/api/portals/${key}/toggle`, { method: "PUT", body: JSON.stringify({ enabled }) });
    await load();
  }

  async function bulkToggle(enabled: boolean) {
    await apiFetch("/api/portals/bulk-toggle", { method: "PUT", body: JSON.stringify({ enabled }) });
    await load();
  }

  async function saveConnection(e: React.FormEvent) {
    e.preventDefault();
    if (!connecting) return;
    try {
      await apiFetch(`/api/portals/${connecting.portal_key}/connect`, {
        method: "POST",
        body: JSON.stringify({ feed_url: feedUrl, api_key: apiKey, account_email: email, consent_granted: consent }),
      });
      setMsg(`Saved encrypted connection settings for ${connecting.portal_name}.`);
      setConnecting(null);
      setFeedUrl(""); setApiKey(""); setEmail("");
      await load();
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Job Portals</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Select one or multiple platforms simultaneously. Live public APIs work out of the box; restricted portals use compliant assisted workflows.
          </p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => bulkToggle(true)} className="btn-secondary">Select All</button>
          <button onClick={() => bulkToggle(false)} className="btn-secondary">Deselect All</button>
        </div>
      </div>

      {msg && (
        <div className="rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-sm text-indigo-700 dark:bg-indigo-950/40 dark:border-indigo-900 dark:text-indigo-200">
          {msg}
        </div>
      )}

      <div className="grid md:grid-cols-2 gap-4">
        {portals.map((p) => {
          const isPublic = p.integration_type === "public_api";
          return (
            <div key={p.portal_key} className="card p-4 flex flex-col justify-between gap-3">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <label className="flex items-center gap-2.5 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={p.enabled}
                      onChange={(e) => toggleOne(p.portal_key, e.target.checked)}
                      className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                    />
                    <span className="font-semibold text-base">{p.portal_name}</span>
                  </label>
                  <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-medium border ${
                    isPublic
                      ? "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-900"
                      : "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-900"
                  }`}>
                    {isPublic ? <CheckCircle2 className="h-3 w-3" /> : <ShieldAlert className="h-3 w-3" />}
                    {isPublic ? "Live Public API" : "Compliant Assisted"}
                  </span>
                </div>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-2 leading-relaxed">{p.notes}</p>
                <div className="flex flex-wrap gap-3 text-[11px] text-slate-500 mt-2.5">
                  <span>Status: <strong className="text-slate-700 dark:text-slate-300">{p.connection_status}</strong></span>
                  <span>Last Run: <strong>{p.jobs_found_last_run}</strong> jobs</span>
                  {p.has_credentials && <span className="text-emerald-600 font-medium">Encrypted config saved</span>}
                </div>
              </div>
              <div className="flex items-center justify-between pt-2 border-t border-slate-100 dark:border-slate-800">
                <a href={p.default_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs text-indigo-600 hover:underline">
                  <Globe className="h-3.5 w-3.5" /> Open Portal <ExternalLink className="h-3 w-3" />
                </a>
                <button onClick={() => setConnecting(p)} className="btn-secondary text-xs py-1.5">
                  <KeyRound className="h-3.5 w-3.5" /> Configure
                </button>
              </div>
            </div>
          );
        })}
      </div>

      {connecting && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <form onSubmit={saveConnection} className="card w-full max-w-md p-6 space-y-4">
            <h3 className="font-semibold text-base">Configure {connecting.portal_name}</h3>
            <p className="text-xs text-slate-500">Credentials are encrypted with Fernet before being stored in the database.</p>
            <div>
              <label className="text-xs font-medium text-slate-600 dark:text-slate-300">Authorized RSS / Atom Feed URL (Optional)</label>
              <input type="url" className="input mt-1" placeholder="https://..." value={feedUrl} onChange={(e) => setFeedUrl(e.target.value)} />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-600 dark:text-slate-300">Official API Key / Token (Optional)</label>
              <input type="password" className="input mt-1" placeholder="Stored encrypted" value={apiKey} onChange={(e) => setApiKey(e.target.value)} />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-600 dark:text-slate-300">Account Email Reference (Optional)</label>
              <input type="email" className="input mt-1" value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <label className="flex items-start gap-2 text-xs text-slate-600 dark:text-slate-300">
              <input required type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-0.5" />
              I grant explicit consent for AI JobApply to store these settings encrypted for authorized job discovery only.
            </label>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setConnecting(null)} className="btn-secondary">Cancel</button>
              <button type="submit" className="btn-primary">Save Encrypted</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
