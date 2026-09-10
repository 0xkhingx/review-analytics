"use client";
import { useRef, useState } from "react";
import { Loader2, UploadCloud } from "lucide-react";
import { API, KEY } from "../../lib/api";
import { PageShell, EmptyState, ErrorState } from "../../components/chrome";
import { Button } from "../../components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/card";
import { Badge } from "../../components/ui/badge";
import { Progress } from "../../components/ui/feedback";

type Job = { id: string; status: string; total_rows: number; ok: number; errors: number; deduped: number; row_errors: { row: number; error: string }[] };

const MODES = [
  { id: "async", label: "Async", hint: "recommended — non-blocking" },
  { id: "sync", label: "Sync", hint: "small files only" },
] as const;

export default function UploadPage() {
  const [mode, setMode] = useState<"sync" | "async">("async");
  const [phase, setPhase] = useState<"idle" | "uploading" | "queued" | "done" | "error">("idle");
  const [result, setResult] = useState<any>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState("");
  const [elapsed, setElapsed] = useState(0);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  async function poll(id: string, t0: number) {
    if (timer.current) clearInterval(timer.current);
    timer.current = setInterval(async () => {
      try {
        const r = await fetch(`${API}/api/imports/${id}`, { headers: { "X-API-Key": KEY } });
        const j = (await r.json()) as Job;
        setJob(j);
        setElapsed(Date.now() - t0);
        if (j.status === "completed" || j.status === "failed") {
          if (timer.current) clearInterval(timer.current);
          setPhase(j.status === "completed" ? "done" : "error");
          if (j.status === "failed") setError(JSON.stringify(j.row_errors?.[0] || j));
        }
      } catch (e: any) {
        if (timer.current) clearInterval(timer.current);
        setError(String(e.message || e));
        setPhase("error");
      }
    }, 1000);
  }

  async function send(f: File) {
    setPhase("uploading"); setError(""); setResult(null); setJob(null); setElapsed(0);
    const t0 = Date.now();
    try {
      const fd = new FormData();
      fd.append("file", f);
      const endpoint = mode === "sync" ? "/api/uploads" : "/api/uploads/async";
      const r = await fetch(`${API}${endpoint}`, { method: "POST", headers: { "X-API-Key": KEY }, body: fd });
      const body = await r.json();
      if (!r.ok) throw new Error(typeof body === "string" ? body : JSON.stringify(body));
      if (mode === "sync") {
        setResult({ ...body, request_ms: Date.now() - t0 });
        setPhase("done");
      } else {
        setResult(body);
        setPhase("queued");
        poll(body.import_id, t0);
      }
    } catch (e: any) { setError(String(e.message || e)); setPhase("error"); }
  }

  const progress = job && job.total_rows ? Math.round(((job.ok + job.errors + job.deduped) / job.total_rows) * 100) : 0;

  return (
    <PageShell active="/upload" title="Upload" description="CSV/JSON · 10MB / 50k-row caps · duplicates rejected by content hash + external_id.">
      <Card>
        <CardHeader>
          <CardTitle>New import</CardTitle>
          <CardDescription>Pick a mode, then choose a file. Async classifies in a background worker.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex gap-2">
            {MODES.map((m) => (
              <Button key={m.id} variant={mode === m.id ? "default" : "outline"} size="sm" onClick={() => setMode(m.id)} title={m.hint}>
                {m.label}
              </Button>
            ))}
          </div>
          <label className="flex cursor-pointer flex-col items-center gap-2 rounded-xl border border-dashed p-10 text-center transition-colors hover:bg-accent">
            <UploadCloud className="size-6 text-muted-foreground" />
            <span className="text-sm font-medium">{phase === "uploading" ? "Uploading…" : "Choose a .csv or .json file"}</span>
            <input type="file" accept=".csv,.json" className="hidden" onChange={(e) => e.target.files && send(e.target.files[0])} />
          </label>
          {(phase === "uploading" || phase === "queued") && (
            <div className="space-y-2 rounded-lg bg-muted p-4">
              <div className="flex items-center gap-2 text-sm">
                <Loader2 className="size-4 animate-spin" />
                {phase === "uploading" ? "Uploading…" : `Worker classifying… ${(elapsed / 1000).toFixed(0)}s elapsed`}
              </div>
              {job && job.total_rows > 0 && <Progress value={progress} />}
            </div>
          )}
          {phase === "error" && <ErrorState message={error} />}
          {phase === "done" && result && !job && (
            <div className="flex gap-2 text-sm">
              <Badge variant="secondary">ok: {result.ok}</Badge>
              <Badge variant="secondary">errors: {result.errors}</Badge>
              <Badge variant="secondary">deduped: {result.deduped}</Badge>
            </div>
          )}
          {job && (phase === "done" || phase === "queued") && (
            <div className="space-y-3">
              <div className="flex items-center gap-2">
                <Badge variant={job.status === "completed" ? "positive" : "secondary"}>{job.status}</Badge>
                <span className="text-xs text-muted-foreground">{job.id.slice(0, 8)} · {(elapsed / 1000).toFixed(1)}s · {job.ok} ok / {job.errors} errors / {job.deduped} deduped of {job.total_rows}</span>
              </div>
              {job.row_errors?.length > 0 && (
                <div className="rounded-lg border p-3 text-xs">
                  <p className="mb-2 font-medium">Row errors — showing {Math.min(10, job.row_errors.length)} of {job.row_errors.length} served (200 stored per import)</p>
                  <ul className="space-y-1 text-muted-foreground">
                    {job.row_errors.slice(0, 10).map((e, i) => <li key={i}>row {e.row}: {e.error}</li>)}
                  </ul>
                </div>
              )}
            </div>
          )}
          {phase === "idle" && <EmptyState title="No import yet" hint="Upload a file to see validation, dedup, and classification results here." />}
        </CardContent>
      </Card>
    </PageShell>
  );
}
