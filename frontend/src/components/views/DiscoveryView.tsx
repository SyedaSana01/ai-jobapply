"use client";

import { useEffect, useState } from "react";
import {
  Search,
  Sparkles,
  ExternalLink,
  Plus,
  Loader2,
  CheckSquare,
  Zap,
  Filter,
} from "lucide-react";
import { apiFetch } from "@/lib/api";

export default function DiscoveryView() {
  const [jobs, setJobs] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [discovering, setDiscovering] = useState(false);
  const [report, setReport] = useState<any>(null);
  const [message, setMessage] = useState("");
  const [search, setSearch] = useState("");
  const [minScore, setMinScore] = useState(0);
  const [fresherOnly, setFresherOnly] = useState(false);
  const [showImport, setShowImport] = useState(false);
  const [importForm, setImportForm] = useState({
    portal: "LinkedIn",
    company_name: "",
    job_title: "",
    application_url: "",
    location: "",
    work_mode: "Remote",
    employment_type: "Full-time",
    experience_required: "Fresher / 0-1 years",
    salary_raw: "Undisclosed",
    description: "",
    easy_apply: true,
  });

  async function loadJobs() {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      if (search) qs.set("search", search);
      if (minScore > 0) qs.set("min_score", String(minScore));
      if (fresherOnly) qs.set("fresher_only", "true");
      const res = await apiFetch(`/api/jobs?${qs.toString()}`);
      setJobs(res.items || []);
      setTotal(res.total || 0);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadJobs();
  }, [minScore, fresherOnly]);

  async function handleDiscover() {
    setDiscovering(true);
    setMessage("");
    try {
      const res = await apiFetch("/api/jobs/discover", {
        method: "POST",
        body: JSON.stringify({ limit_per_portal: 25 }),
      });
      setReport(res);
      setMessage(
        `Live discovery complete: ${res.new_jobs_saved} new unique jobs saved (${res.duplicates_skipped} duplicates skipped, ${res.excluded_count} excluded).`
      );
      await loadJobs();
    } catch (err: any) {
      setMessage(`Error: ${err.message}`);
    } finally {
      setDiscovering(false);
    }
  }

  async function handleQueue(jobId: number) {
    setMessage("");
    try {
      const res = await apiFetch("/api/applications/queue", {
        method: "POST",
        body: JSON.stringify({ job_ids: [jobId] }),
      });
      const r = res.results?.[0];
      if (!r) {
        const errMsg = res.errors?.[0]?.message || "Application could not be queued.";
        setMessage(`Error: ${errMsg}`);
        return;
      }
      if (r.automation_state === "submitted") {
        setMessage(`Success: ${r.message || "Application submitted and synced to Excel."}`);
      } else if (r.automation_state === "already_submitted") {
        setMessage(`Duplicate prevented: ${r.message || "Already queued or submitted."}`);
      } else if (r.automation_state === "failed") {
        setMessage(`Error (${r.error_code || "FAILED"}): ${r.message || "Application failed validation."}`);
      } else if (r.missing_fields?.length > 0) {
        setMessage(
          `Action Required (${r.error_code || "MISSING_FIELDS"}): ${r.message} (Not marked as Applied and not exported to Excel yet.)`
        );
      } else {
        setMessage(
          `Prepared (${r.automation_state.replace(/_/g, " ")}): ${r.message || "Review in Application Tracker."}`
        );
      }
    } catch (err: any) {
      setMessage(`Error: ${err.message}`);
    }
  }

  async function handleApplyNow(jobId: number) {
    setMessage("");
    try {
      const res = await apiFetch("/api/applications/apply-now", {
        method: "POST",
        body: JSON.stringify({ job_id: jobId }),
      });
      const stepLines = (res.steps || []).map((s: any) => `[${s.status.toUpperCase()}] ${s.step}: ${s.detail}`).join(" • ");
      if (res.outcome === "submitted") {
        setMessage(`SUBMITTED & VERIFIED (${res.confirmation_ref}): ${res.message} — ${stepLines}`);
      } else {
        setMessage(`${res.outcome.replace(/_/g, " ").toUpperCase()} (${res.error_code || "INFO"}): ${res.message} — ${stepLines}`);
      }
    } catch (err: any) {
      setMessage(`Apply Now error: ${err.message}`);
    }
  }

  async function handleImport(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/api/jobs/import", { method: "POST", body: JSON.stringify(importForm) });
      setShowImport(false);
      setImportForm({ ...importForm, company_name: "", job_title: "", application_url: "", description: "" });
      setMessage("Job imported, scored by AI matcher, and deduplicated.");
      await loadJobs();
    } catch (err: any) {
      setMessage(`Import error: ${err.message}`);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">AI Job Discovery</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Searches all enabled portals simultaneously, deduplicates across platforms, and ranks jobs 0–100.
          </p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => setShowImport(!showImport)} className="btn-secondary">
            <Plus className="h-4 w-4" />
            Import Job URL
          </button>
          <button onClick={handleDiscover} disabled={discovering} className="btn-primary">
            {discovering ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            {discovering ? "Searching Live Portals..." : "Run Live Discovery"}
          </button>
        </div>
      </div>

      {message && (
        <div className="rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-3 text-sm text-indigo-800 dark:border-indigo-900/60 dark:bg-indigo-950/40 dark:text-indigo-200">
          {message}
        </div>
      )}

      {report?.portal_report && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {Object.entries(report.portal_report).map(([k, v]: any) => (
            <div key={k} className="card p-3 text-xs">
              <div className="font-semibold">{v.portal_name}</div>
              <div className="text-slate-500 mt-0.5">
                {v.error ? <span className="text-rose-500">Error: {v.error}</span> : `${v.count} live listing(s)`}
              </div>
            </div>
          ))}
        </div>
      )}

      {showImport && (
        <form onSubmit={handleImport} className="card p-5 space-y-4">
          <h3 className="font-semibold text-sm">Import Job from Any Portal (Naukri, LinkedIn, Indeed, etc.)</h3>
          <div className="grid md:grid-cols-3 gap-3">
            <select className="input" value={importForm.portal} onChange={(e) => setImportForm({ ...importForm, portal: e.target.value })}>
              {["Naukri", "LinkedIn", "Indeed", "Wellfound", "Foundit", "Internshala", "Glassdoor", "Himalayas", "Remote OK", "Other"].map((p) => (
                <option key={p} value={p}>{p}</option>
              ))}
            </select>
            <input required className="input" placeholder="Company Name" value={importForm.company_name} onChange={(e) => setImportForm({ ...importForm, company_name: e.target.value })} />
            <input required className="input" placeholder="Job Title" value={importForm.job_title} onChange={(e) => setImportForm({ ...importForm, job_title: e.target.value })} />
            <input required type="url" className="input md:col-span-2" placeholder="Application URL (https://...)" value={importForm.application_url} onChange={(e) => setImportForm({ ...importForm, application_url: e.target.value })} />
            <input className="input" placeholder="Location" value={importForm.location} onChange={(e) => setImportForm({ ...importForm, location: e.target.value })} />
            <select className="input" value={importForm.work_mode} onChange={(e) => setImportForm({ ...importForm, work_mode: e.target.value })}>
              <option>Remote</option><option>Hybrid</option><option>On-site</option>
            </select>
            <input className="input" placeholder="Salary (e.g. 6 LPA or Undisclosed)" value={importForm.salary_raw} onChange={(e) => setImportForm({ ...importForm, salary_raw: e.target.value })} />
            <input className="input" placeholder="Experience Required" value={importForm.experience_required} onChange={(e) => setImportForm({ ...importForm, experience_required: e.target.value })} />
          </div>
          <textarea className="input" rows={2} placeholder="Paste job description for AI matching & resume selection..." value={importForm.description} onChange={(e) => setImportForm({ ...importForm, description: e.target.value })} />
          <div className="flex items-center justify-between">
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={importForm.easy_apply} onChange={(e) => setImportForm({ ...importForm, easy_apply: e.target.checked })} />
              Easy Apply / Simple application form
            </label>
            <div className="flex gap-2">
              <button type="button" onClick={() => setShowImport(false)} className="btn-secondary">Cancel</button>
              <button type="submit" className="btn-primary">Import &amp; Score</button>
            </div>
          </div>
        </form>
      )}

      {/* Filters */}
      <div className="card p-4 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="h-4 w-4 absolute left-3 top-2.5 text-slate-400" />
          <input
            className="input pl-9"
            placeholder="Search job title, company, or location..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && loadJobs()}
          />
        </div>
        <button onClick={loadJobs} className="btn-secondary">
          <Filter className="h-4 w-4" />
          Apply
        </button>
        <div className="flex items-center gap-2 text-sm">
          <span className="text-slate-500">Min Score:</span>
          <select className="input w-24" value={minScore} onChange={(e) => setMinScore(Number(e.target.value))}>
            <option value={0}>All</option>
            <option value={45}>45+</option>
            <option value={60}>60+</option>
            <option value={75}>75+</option>
          </select>
        </div>
        <label className="flex items-center gap-2 text-sm cursor-pointer">
          <input type="checkbox" checked={fresherOnly} onChange={(e) => setFresherOnly(e.target.checked)} />
          Fresher-friendly only
        </label>
        <span className="text-xs text-slate-500 ml-auto">{total} jobs ranked</span>
      </div>

      {/* Results */}
      <div className="space-y-3">
        {loading && <div className="text-sm text-slate-500">Loading ranked jobs...</div>}
        {!loading && jobs.length === 0 && (
          <div className="card p-10 text-center">
            <Sparkles className="h-8 w-8 mx-auto text-indigo-500 mb-3" />
            <div className="font-semibold mb-1">No jobs discovered yet</div>
            <p className="text-sm text-slate-500 mb-4">Click &quot;Run Live Discovery&quot; to fetch real listings from enabled portals (Remote OK, Himalayas, Arbeitnow).</p>
            <button onClick={handleDiscover} className="btn-primary">Run Live Discovery Now</button>
          </div>
        )}
        {jobs.map((j) => {
          const scoreColor =
            j.relevance_score >= 70
              ? "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-900"
              : j.relevance_score >= 50
              ? "bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-950/50 dark:text-indigo-300 dark:border-indigo-900"
              : "bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700";

          return (
            <div key={j.id} className="card p-4 hover:border-indigo-300 dark:hover:border-indigo-700 transition">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div className="space-y-1.5 flex-1 min-w-[260px]">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="font-semibold text-base">{j.job_title}</h3>
                    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${scoreColor}`}>
                      {j.relevance_score}/100 Match
                    </span>
                    {j.is_fresher_friendly && (
                      <span className="inline-flex rounded-full bg-amber-50 border border-amber-200 text-amber-700 px-2 py-0.5 text-[11px] font-medium dark:bg-amber-950/40 dark:border-amber-900 dark:text-amber-300">
                        Fresher-Friendly
                      </span>
                    )}
                    {j.easy_apply && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-violet-50 border border-violet-200 text-violet-700 px-2 py-0.5 text-[11px] font-medium">
                        <Zap className="h-3 w-3" /> Easy Apply
                      </span>
                    )}
                  </div>
                  <div className="text-sm text-slate-600 dark:text-slate-300">
                    <span className="font-medium">{j.company_name}</span> • {j.portal} • {j.location} ({j.work_mode})
                  </div>
                  <div className="flex flex-wrap gap-3 text-xs text-slate-500">
                    <span>Salary: {j.salary_raw}</span>
                    <span>Type: {j.employment_type}</span>
                    <span>Exp: {j.experience_required}</span>
                    {j.posting_date && <span>Posted: {j.posting_date}</span>}
                  </div>
                  {j.matched_skills?.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {j.matched_skills.map((s: string) => (
                        <span key={s} className="rounded bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 px-2 py-0.5 text-[11px]">
                          ✓ {s}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
                <div className="flex flex-col sm:flex-row gap-2 shrink-0">
                  <a href={j.application_url} target="_blank" rel="noreferrer" className="btn-secondary text-xs">
                    <ExternalLink className="h-3.5 w-3.5" />
                    Open Link
                  </a>
                  <button onClick={() => handleApplyNow(j.id)} className="btn-primary text-xs">
                    <Zap className="h-3.5 w-3.5" />
                    Apply Now
                  </button>
                  <button onClick={() => handleQueue(j.id)} className="btn-secondary text-xs">
                    <CheckSquare className="h-3.5 w-3.5" />
                    Queue
                  </button>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
