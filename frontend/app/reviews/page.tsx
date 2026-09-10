"use client";
import { useEffect, useState } from "react";
import { Pencil } from "lucide-react";
import { api } from "../../lib/api";
import { PageShell, EmptyState, ErrorState } from "../../components/chrome";
import { Button } from "../../components/ui/button";
import { Input } from "../../components/ui/input";
import { Badge, sentimentVariant } from "../../components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "../../components/ui/table";
import { Skeleton } from "../../components/ui/feedback";
import { Dialog, DialogFooter } from "../../components/ui/dialog";

const SENTS = ["", "positive", "neutral", "negative"];
const TOPICS = ["delivery", "pricing", "support", "quality", "other"];

function CorrectDialog({ review, onClose, onSaved }: { review: any; onClose: () => void; onSaved: () => void }) {
  const [sent, setSent] = useState(review.sentiment || "neutral");
  const [topics, setTopics] = useState<string[]>(review.topics || []);
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState("");
  function toggle(t: string) {
    setTopics((prev) => (prev.includes(t) ? prev.filter((x) => x !== t) : [...prev, t]));
  }
  async function save() {
    setSaving(true); setErr("");
    try {
      await api(`/api/reviews/${review.id}/correction`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sentiment: sent, topics }),
      });
      onSaved();
      onClose();
    } catch (e: any) { setErr(String(e.message || e)); }
    finally { setSaving(false); }
  }
  return (
    <Dialog open onClose={onClose} title="Correct prediction" description="Overrides update the rolling accuracy tracker.">
      <p className="mb-3 rounded-md bg-muted p-2 text-xs">&quot;{review.text}&quot;</p>
      <p className="mb-1 text-xs font-medium">Sentiment</p>
      <div className="mb-3 flex gap-1">
        {(["positive", "neutral", "negative"] as const).map((s) => (
          <Button key={s} size="sm" variant={sent === s ? "default" : "outline"} onClick={() => setSent(s)}>{s}</Button>
        ))}
      </div>
      <p className="mb-1 text-xs font-medium">Topics</p>
      <div className="flex flex-wrap gap-1">
        {TOPICS.map((t) => (
          <Button key={t} size="sm" variant={topics.includes(t) ? "default" : "outline"} onClick={() => toggle(t)}>{t}</Button>
        ))}
      </div>
      {err && <p className="mt-2 text-xs text-red-600">{err}</p>}
      <DialogFooter>
        <Button variant="ghost" size="sm" onClick={onClose}>Cancel</Button>
        <Button size="sm" disabled={saving} onClick={save}>{saving ? "Saving..." : "Save correction"}</Button>
      </DialogFooter>
    </Dialog>
  );
}

export default function ReviewsPage() {
  const [data, setData] = useState<any>(null);
  const [q, setQ] = useState("");
  const [sent, setSent] = useState("");
  const [topic, setTopic] = useState("");
  const [state, setState] = useState("loading");
  const [editing, setEditing] = useState<any>(null);
  async function load() {
    setState("loading");
    try {
      const p = new URLSearchParams({ page: "1", limit: "20" });
      if (q) p.set("search", q);
      if (sent) p.set("sentiment", sent);
      if (topic) p.set("topic", topic);
      setData(await api(`/api/reviews?${p}`));
      setState("done");
    } catch { setState("error"); }
  }
  useEffect(() => { load(); }, []);

  return (
    <PageShell active="/reviews" title="Reviews" description="Search and filter classified reviews. Overrides feed the correction loop.">
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search review text..." className="max-w-xs" />
        <div className="flex gap-1">
          {SENTS.map((s) => (
            <Button key={s} size="sm" variant={sent === s ? "default" : "outline"} onClick={() => setSent(s)}>{s || "all"}</Button>
          ))}
        </div>
        <select value={topic} onChange={(e) => setTopic(e.target.value)} className="h-8 rounded-md border bg-background px-2 text-xs">
          <option value="">all topics</option>
          {TOPICS.map((t) => <option key={t} value={t}>{t}</option>)}
        </select>
        <Button size="sm" variant="secondary" onClick={load}>Apply</Button>
      </div>
      {state === "loading" && <div className="space-y-2"><Skeleton className="h-12 w-full" /><Skeleton className="h-12 w-full" /><Skeleton className="h-12 w-full" /></div>}
      {state === "error" && <ErrorState message="Failed to load reviews. Is the API running? Check /health." />}
      {state === "done" && (!data?.items?.length ? (
        <EmptyState title="No reviews match" hint="Upload a CSV first, or clear the search/filters." />
      ) : (
        <>
          <p className="mb-2 text-xs text-muted-foreground">{data.total} matching reviews</p>
          <Table>
            <TableHeader><TableRow><TableHead>Sentiment</TableHead><TableHead>Topics</TableHead><TableHead>Review</TableHead><TableHead>Rating</TableHead><TableHead></TableHead></TableRow></TableHeader>
            <TableBody>
              {data.items.map((r: any) => (
                <TableRow key={r.id}>
                  <TableCell><Badge variant={sentimentVariant(r.sentiment)}>{r.sentiment}</Badge></TableCell>
                  <TableCell><span className="text-xs text-muted-foreground">{(r.topics || []).join(", ")}</span></TableCell>
                  <TableCell className="max-w-md">{r.text}</TableCell>
                  <TableCell>{r.rating ?? "-"}</TableCell>
                  <TableCell>
                    <Button size="sm" variant="ghost" onClick={() => setEditing(r)} title="Correct prediction">
                      <Pencil className="size-3" />
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </>
      ))}
      {editing && <CorrectDialog review={editing} onClose={() => setEditing(null)} onSaved={load} />}
    </PageShell>
  );
}
