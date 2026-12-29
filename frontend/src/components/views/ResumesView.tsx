"use client";

import { useEffect, useState } from "react";
import { Upload, FileText, Trash2, CheckCircle2, Sparkles, Loader2 } from "lucide-react";
import { apiFetch } from "@/lib/api";

export default function ResumesView() {
  const [resumes, setResumes] = useState<any[]>([]);
  const [jobs, setJobs] = useState<any[]>([]);
  const [title, setTitle] = useState("");
  const [version, setVersion] = useState("v1.0");
  const [targetRole, setTargetRole] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [tailorJobId, setTailorJobId] = useState<string>("");
  const [msg, setMsg] = useState("");

  async function load() {
    const [r, j] = await Promise.all([apiFetch("/api/resumes"), apiFetch("/api/jobs?limit=30")]);
    setResumes(r);
    setJobs(j.items || []);
  }

  useEffect(() => {
    load();
  }, []);

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setMsg("");
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("title", title || file.name.replace(/\.[^.]+$/, ""));
      fd.append("version_label", version);
      fd.append("target_role", targetRole);
      fd.append("is_default", resumes.length === 0 ? "true" : "false");
      await apiFetch("/api/resumes/upload", { method: "POST", body: fd });
      setTitle(""); setTargetRole(""); setFile(null);
      setMsg("Resume uploaded, parsed, and verified skills extracted.");
      await load();
    } catch (err: any) {
      setMsg(`Upload error: ${err.message}`);
    } finally {
      setUploading(false);
    }
  }

  async function setDefault(id: number) {
    await apiFetch(`/api/resumes/${id}`, { method: "PUT", body: JSON.stringify({ is_default: true }) });
    await load();
  }

  async function approveResume(id: number, approved: boolean) {
    await apiFetch(`/api/resumes/${id}`, { method: "PUT", body: JSON.stringify({ approved_for_use: approved }) });
    await load();
  }

  async function removeResume(id: number) {
    await apiFetch(`/api/resumes/${id}`, { method: "DELETE" });
    await load();
  }

  async function tailor(resumeId: number) {
    if (!tailorJobId) {
      setMsg("Select a target job first to generate a truthful tailoring plan.");
      return;
    }
    const res = await apiFetch(`/api/resumes/${resumeId}/tailor`, {
      method: "POST",
      body: JSON.stringify({ job_id: Number(tailorJobId) }),
    });
    setMsg(`Created draft tailored version '${res.resume.title}' pending your review and approval.`);
    await load();
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">AI Resume Manager</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Upload PDF/DOCX/TXT resumes, extract verified skills, maintain versions, and create truthful job-tailored plans for approval.
        </p>
      </div>

      {msg && (
        <div className="rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-sm text-indigo-800 dark:bg-indigo-950/40 dark:border-indigo-900 dark:text-indigo-200">
          {msg}
        </div>
      )}

      <form onSubmit={handleUpload} className="card p-5 space-y-4">
        <h3 className="font-semibold text-sm flex items-center gap-2"><Upload className="h-4 w-4 text-indigo-600" /> Upload New Resume</h3>
        <div className="grid md:grid-cols-4 gap-3">
          <input className="input" placeholder="Resume Title (e.g. Data Analyst CV)" value={title} onChange={(e) => setTitle(e.target.value)} />
          <input className="input" placeholder="Version (e.g. v1.0)" value={version} onChange={(e) => setVersion(e.target.value)} />
          <input className="input" placeholder="Target Role (Optional)" value={targetRole} onChange={(e) => setTargetRole(e.target.value)} />
          <input required type="file" accept=".pdf,.docx,.txt" className="input text-xs py-1.5" onChange={(e) => setFile(e.target.files?.[0] || null)} />
        </div>
        <button type="submit" disabled={uploading || !file} className="btn-primary">
          {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
          Upload &amp; Extract Skills
        </button>
      </form>

      {jobs.length > 0 && (
        <div className="card p-4 flex flex-wrap items-center gap-3">
          <span className="text-sm font-medium">Target Job for Tailoring:</span>
          <select className="input max-w-md" value={tailorJobId} onChange={(e) => setTailorJobId(e.target.value)}>
            <option value="">Select a discovered job...</option>
            {jobs.map((j) => (
              <option key={j.id} value={j.id}>{j.job_title} — {j.company_name} ({j.relevance_score}/100)</option>
            ))}
          </select>
        </div>
      )}

      <div className="grid md:grid-cols-2 gap-4">
        {resumes.length === 0 && (
          <div className="card p-8 text-center text-sm text-slate-400 md:col-span-2">
            No resumes uploaded yet. Upload a PDF, DOCX, or TXT file to enable AI skill matching.
          </div>
        )}
        {resumes.map((r) => (
          <div key={r.id} className="card p-5 space-y-3">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <FileText className="h-5 w-5 text-indigo-600 shrink-0" />
                <div>
                  <div className="font-semibold text-sm">{r.title}</div>
                  <div className="text-xs text-slate-500">{r.original_filename} • {r.version_label} • {r.file_type.toUpperCase()}</div>
                </div>
              </div>
              <div className="flex gap-1.5">
                {r.is_default && <span className="rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200 px-2 py-0.5 text-[11px] font-medium">Default</span>}
                {r.is_tailored && <span className="rounded-full bg-violet-50 text-violet-700 border border-violet-200 px-2 py-0.5 text-[11px] font-medium">Tailored</span>}
              </div>
            </div>

            {r.skills?.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {r.skills.slice(0, 12).map((s: string) => (
                  <span key={s} className="rounded bg-slate-100 dark:bg-slate-800 px-2 py-0.5 text-[11px]">{s}</span>
                ))}
              </div>
            )}

            {r.tailoring_notes && (
              <pre className="whitespace-pre-wrap rounded-lg bg-slate-50 dark:bg-slate-800/60 p-3 text-[11px] text-slate-600 dark:text-slate-300 font-sans">
                {r.tailoring_notes}
              </pre>
            )}

            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100 dark:border-slate-800">
              <div className="flex gap-2">
                {!r.is_default && (
                  <button onClick={() => setDefault(r.id)} className="btn-secondary text-xs py-1">Set Default</button>
                )}
                <button onClick={() => approveResume(r.id, !r.approved_for_use)} className="btn-secondary text-xs py-1">
                  <CheckCircle2 className={`h-3.5 w-3.5 ${r.approved_for_use ? "text-emerald-600" : "text-slate-400"}`} />
                  {r.approved_for_use ? "Approved" : "Approve"}
                </button>
                <button onClick={() => tailor(r.id)} className="btn-secondary text-xs py-1">
                  <Sparkles className="h-3.5 w-3.5 text-indigo-600" /> Tailor
                </button>
              </div>
              <button onClick={() => removeResume(r.id)} className="text-rose-500 hover:text-rose-700 p-1">
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
