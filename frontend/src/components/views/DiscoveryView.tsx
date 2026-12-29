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
  CheckCircle2,
  AlertTriangle,
  PauseCircle,
  RefreshCw,
  X,
  ClipboardList,
} from "lucide-react";
import { apiFetch } from "@/lib/api";

interface Props {
  onNavigate?: (tab: string) => void;
  onApplied?: () => void;
}

type ModalState =
  | null
  | {
      phase: "processing" | "submitted" | "action_required" | "failed";
      job: any;
      result?: any;
      error?: string;
    };

export default function DiscoveryView({ onNavigate, onApplied }: Props) {
  const [jobs, setJobs] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [discovering, setDiscovering] = useState(false);
  const [applyingJobId, setApplyingJobId] = useState<number | null>(null);
  const [recentAppliedIds, setRecentAppliedIds] = useState<Record<number, boolean>>({});
  const [modal, setModal] = useState<ModalState>(null);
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
        setMessage(`Error: ${res.errors?.[0]?.message || "Application could not be queued."}`);
        return;
      }
      if (r.automation_state === "already_submitted") {
        setMessage(`Duplicate prevented: ${r.message}`);
      } else {
        setMessage(`${r.automation_state.replace(/_/g, " ").toUpperCase()}: ${r.message}`);
      }
      await loadJobs();
      onApplied?.();
    } catch (err: any) {
      setMessage(`Error: ${err.message}`);
    }
  }

  async function handleApplyNow(job: any) {
    if (job.already_applied) return;
    setApplyingJobId(job.id);
    setModal({ phase: "processing", job });
    setMessage("");
    try {
      const res = await apiFetch("/api/applications/apply-now", {
        method: "POST",
        body: JSON.stringify({ job_id: job.id }),
      });

      if (res.outcome === "submitted") {
        setRecentAppliedIds((prev) => ({ ...prev, [job.id]: true }));
        setModal({ phase: "submitted", job, result: res });
      } else if (res.outcome === "already_submitted") {
        setModal({ phase: "submitted", job, result: res });
      } else if (res.outcome === "manual_action_required") {
        setModal({ phase: "action_required", job, result: res });
      } else {
        setModal({ phase: "failed", job, result: res, error: res.message });
      }
      await loadJobs();
      onApplied?.();
    } catch (err: any) {
      setModal({ phase: "failed", job, error: err.message || "Backend request failed." });
    } finally {
      setApplyingJobId(null);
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

  function renderApplyButton(j: any) {
    const isProcessing = applyingJobId === j.id;
    const isJustApplied = !!recentAppliedIds[j.id];
    const isAlreadyApplied = !!j.already_applied && !isJustApplied;
    const needsManual = j.automation_state === "manual_action_required";
    const isFailed = j.automation_state === "failed" || j.application_status === "Application Failed";

    if (isProcessing) {
      return (
        <button disabled className="btn-primary text-xs min-w-[140px]">
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
          Processing...
        </button>
      );
    }
    if (isJustApplied) {
      return (
        <button disabled className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-medium text-white min-w-[140px]">
          <CheckCircle2 className="h-3.5 w-3.5" />
          Applied Successfully
        </button>
      );
    }
    if (isAlreadyApplied) {
      return (
        <button disabled className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-slate-200 dark:bg-slate-800 px-3.5 py-2 text-xs font-medium text-slate-600 dark:text-slate-400 cursor-not-allowed min-w-[140px]">
          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
          Already Applied
        </button>
      );
    }
    if (isFailed) {
      return (
        <button onClick={() => handleApplyNow(j)} className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-rose-600 hover:bg-rose-700 px-3.5 py-2 text-xs font-medium text-white transition min-w-[140px]">
          <RefreshCw className="h-3.5 w-3.5" />
          Retry Application
        </button>
      );
    }
    if (needsManual) {
      return (
        <a
          href={j.application_url}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-amber-600 hover:bg-amber-700 px-3.5 py-2 text-xs font-medium text-white transition min-w-[140px]"
        >
          <ExternalLink className="h-3.5 w-3.5" />
          Continue Manually
        </a>
      );
    }
    return (
      <button onClick={() => handleApplyNow(j)} className="btn-primary text-xs min-w-[140px]">
        <Zap className="h-3.5 w-3.5" />
        Apply Now
      </button>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">AI Job Discovery</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Searches all enabled portals simultaneously, deduplicates across platforms, ranks jobs 0–100, and executes verified applications.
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

          const descSnippet = j.description
            ? j.description.length > 220
              ? j.description.slice(0, 220) + "..."
              : j.description
            : "No description provided by portal.";

          return (
            <div key={j.id} className="card p-4 hover:border-indigo-300 dark:hover:border-indigo-700 transition">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div className="space-y-1.5 flex-1 min-w-[260px]">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="font-semibold text-base">{j.job_title}</h3>
                    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${scoreColor}`}>
                      {Math.round(j.relevance_score)}% Match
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
                  <div className="text-sm text-slate-700 dark:text-slate-200">
                    <span className="font-semibold">{j.company_name}</span> • <span className="text-indigo-600 dark:text-indigo-400 font-medium">{j.portal}</span> • {j.location} ({j.work_mode})
                  </div>
                  <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500">
                    <span>Salary: <strong className="text-slate-700 dark:text-slate-300">{j.salary_raw}</strong></span>
                    <span>Type: <strong className="text-slate-700 dark:text-slate-300">{j.employment_type}</strong></span>
                    <span>Exp: {j.experience_required}</span>
                    {j.posting_date && <span>Posted: {j.posting_date}</span>}
                  </div>
                  <p className="text-xs text-slate-500 dark:text-slate-400 leading-relaxed pt-0.5">{descSnippet}</p>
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
                <div className="flex flex-col gap-2 shrink-0">
                  {renderApplyButton(j)}
                  <div className="flex gap-2">
                    <a href={j.application_url} target="_blank" rel="noreferrer" className="btn-secondary text-xs flex-1 py-1.5">
                      <ExternalLink className="h-3.5 w-3.5" />
                      Open
                    </a>
                    {!j.already_applied && (
                      <button onClick={() => handleQueue(j.id)} className="btn-secondary text-xs flex-1 py-1.5">
                        <CheckSquare className="h-3.5 w-3.5" />
                        Queue
                      </button>
                    )}
                  </div>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Real-Time Application Status Pop-up Modal */}
      {modal && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="card w-full max-w-lg p-6 space-y-4 shadow-2xl relative">
            {modal.phase !== "processing" && (
              <button
                onClick={() => setModal(null)}
                className="absolute right-4 top-4 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
              >
                <X className="h-5 w-5" />
              </button>
            )}

            {/* State 1: Processing */}
            {modal.phase === "processing" && (
              <div className="py-6 text-center space-y-3">
                <Loader2 className="h-10 w-10 text-indigo-600 animate-spin mx-auto" />
                <h3 className="text-lg font-semibold">Your application is being processed...</h3>
                <p className="text-sm text-slate-500">
                  Verifying eligibility, loading your resume, opening <strong>{modal.job.company_name}</strong> ({modal.job.portal}), detecting form fields, and checking confirmation.
                </p>
              </div>
            )}

            {/* State 2: Successfully Applied */}
            {modal.phase === "submitted" && (
              <div className="space-y-4">
                <div className="flex items-start gap-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-900 p-4">
                  <CheckCircle2 className="h-6 w-6 text-emerald-600 shrink-0 mt-0.5" />
                  <div>
                    <h3 className="text-base font-bold text-emerald-900 dark:text-emerald-200">
                      {modal.result?.outcome === "already_submitted" ? "Already Applied" : "Application Submitted Successfully!"}
                    </h3>
                    <p className="text-xs text-emerald-700 dark:text-emerald-300 mt-0.5">
                      {modal.result?.message || "Verified and saved to your Application Tracker & Excel workbook."}
                    </p>
                  </div>
                </div>

                <dl className="grid grid-cols-2 gap-3 text-sm bg-slate-50 dark:bg-slate-800/50 rounded-lg p-4">
                  <div>
                    <dt className="text-xs text-slate-500">Company Name</dt>
                    <dd className="font-semibold">{modal.result?.company_name || modal.job.company_name}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-500">Job Role</dt>
                    <dd className="font-semibold">{modal.result?.job_role || modal.job.job_title}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-500">Application Date</dt>
                    <dd className="font-medium">{modal.result?.applied_date || "Today"}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-500">Application Time</dt>
                    <dd className="font-medium">{modal.result?.applied_time || "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-500">Job Portal</dt>
                    <dd className="font-medium">{modal.result?.portal || modal.job.portal}</dd>
                  </div>
                  {modal.result?.confirmation_ref && (
                    <div>
                      <dt className="text-xs text-slate-500">Application Reference</dt>
                      <dd className="font-mono font-semibold text-emerald-700 dark:text-emerald-300">{modal.result.confirmation_ref}</dd>
                    </div>
                  )}
                </dl>

                <div className="flex justify-end gap-2 pt-1">
                  <button onClick={() => setModal(null)} className="btn-secondary">Close</button>
                  <button
                    onClick={() => {
                      setModal(null);
                      onNavigate?.("tracker");
                    }}
                    className="btn-primary"
                  >
                    <ClipboardList className="h-4 w-4" />
                    View Application Tracker
                  </button>
                </div>
              </div>
            )}

            {/* State 3: Action Required */}
            {modal.phase === "action_required" && (
              <div className="space-y-4">
                <div className="flex items-start gap-3 rounded-xl bg-amber-50 dark:bg-amber-950/50 border border-amber-200 dark:border-amber-900 p-4">
                  <PauseCircle className="h-6 w-6 text-amber-600 shrink-0 mt-0.5" />
                  <div>
                    <h3 className="text-base font-bold text-amber-900 dark:text-amber-200">
                      Your application needs your attention.
                    </h3>
                    <p className="text-xs text-amber-800 dark:text-amber-300 mt-1 leading-relaxed">
                      {modal.result?.message}
                    </p>
                  </div>
                </div>

                {modal.result?.missing_fields?.length > 0 && (
                  <div className="text-xs bg-slate-50 dark:bg-slate-800/60 rounded-lg p-3">
                    <strong className="block mb-1">Missing Required Profile Fields:</strong>
                    <ul className="list-disc pl-5 space-y-0.5 text-slate-600 dark:text-slate-300">
                      {modal.result.missing_fields.map((f: string) => <li key={f}>{f}</li>)}
                    </ul>
                  </div>
                )}

                <div className="flex flex-wrap justify-end gap-2 pt-1">
                  <button onClick={() => { setModal(null); onNavigate?.("tracker"); }} className="btn-secondary">
                    <ClipboardList className="h-4 w-4" />
                    View Application Tracker
                  </button>
                  <a
                    href={modal.result?.application_url || modal.job.application_url}
                    target="_blank"
                    rel="noreferrer"
                    className="btn-primary bg-amber-600 hover:bg-amber-700"
                  >
                    <ExternalLink className="h-4 w-4" />
                    Continue Manually
                  </a>
                </div>
              </div>
            )}

            {/* State 4: Failed */}
            {modal.phase === "failed" && (
              <div className="space-y-4">
                <div className="flex items-start gap-3 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-900 p-4">
                  <AlertTriangle className="h-6 w-6 text-rose-600 shrink-0 mt-0.5" />
                  <div>
                    <h3 className="text-base font-bold text-rose-900 dark:text-rose-200">
                      Application submission unsuccessful.
                    </h3>
                    <p className="text-xs text-rose-800 dark:text-rose-300 mt-1">
                      {modal.error || modal.result?.message || "An unexpected error occurred."}
                    </p>
                  </div>
                </div>

                <div className="flex justify-end gap-2 pt-1">
                  <button onClick={() => setModal(null)} className="btn-secondary">Close</button>
                  <button onClick={() => handleApplyNow(modal.job)} className="btn-primary bg-rose-600 hover:bg-rose-700">
                    <RefreshCw className="h-4 w-4" />
                    Retry Application
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
