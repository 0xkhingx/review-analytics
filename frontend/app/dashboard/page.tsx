"use client";
import { useEffect, useState } from "react";
import { TrendingDown, TrendingUp } from "lucide-react";
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from "recharts";
import { api } from "../../lib/api";
import { PageShell, EmptyState, ErrorState } from "../../components/chrome";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../../components/ui/card";
import { Badge } from "../../components/ui/badge";
import { Skeleton } from "../../components/ui/feedback";

function StatCard({ title, value, sub }: { title: string; value: string; sub?: string }) {
  return (
    <Card>
      <CardHeader className="pb-2"><CardDescription>{title}</CardDescription></CardHeader>
      <CardContent>
        <p className="text-3xl font-semibold tracking-tight">{value}</p>
        {sub && <p className="mt-1 text-xs text-muted-foreground">{sub}</p>}
      </CardContent>
    </Card>
  );
}

export default function Dashboard() {
  const [s, setS] = useState<any>(null);
  const [n, setN] = useState("");
  const [acc, setAcc] = useState<any>(null);
  const [trends, setTrends] = useState<any[]>([]);
  const [clusters, setClusters] = useState<any[]>([]);
  const [state, setState] = useState("loading");
  useEffect(() => {
    (async () => {
      try {
        setS(await api("/api/dashboard/summary"));
        setN((await api("/api/dashboard/narrative")).narrative);
        setAcc(await api("/api/corrections/accuracy?last_n=100").catch(() => null));
        setTrends(((await api("/api/dashboard/trends?granularity=day&days=30").catch(() => null))?.series) || []);
        setClusters(((await api("/api/dashboard/clusters").catch(() => null))?.clusters) || []);
        setState("done");
      } catch { setState("error"); }
    })();
  }, []);

  if (state === "loading") return (
    <PageShell active="/dashboard" title="Dashboard" description="Precomputed aggregates — never recalculated per request.">
      <div className="grid gap-4 md:grid-cols-3"><Skeleton className="h-32" /><Skeleton className="h-32" /><Skeleton className="h-32" /></div>
    </PageShell>
  );
  if (state === "error") return (
    <PageShell active="/dashboard" title="Dashboard" description="Precomputed aggregates.">
      <ErrorState message="Dashboard unavailable — check the API and Redis health at /health." />
    </PageShell>
  );
  if (!s?.cached) return (
    <PageShell active="/dashboard" title="Dashboard" description="Precomputed aggregates.">
      <EmptyState title="No data yet" hint="Upload reviews to generate sentiment, topic, and trend aggregates." />
    </PageShell>
  );

  const tot = s.total || 1;
  const neg = s.by_sentiment?.negative || 0;
  const wow = (s.wow_volume_delta || 0) * 100;
  const WowIcon = wow >= 0 ? TrendingUp : TrendingDown;
  const maxTopic = Math.max(1, ...Object.values((s.by_topic || {}) as Record<string, number>).map(Number));

  return (
    <PageShell active="/dashboard" title="Dashboard" description={`Computed ${s.computed_at ? new Date(s.computed_at).toLocaleString() : ""} · served from cache.`}>
      <Card className="mb-4 border-primary/20 bg-primary/[0.03]">
        <CardContent className="pt-6"><p className="text-sm leading-relaxed">{n}</p></CardContent>
      </Card>
      <div className="grid gap-4 md:grid-cols-4">
        <StatCard title="Total reviews" value={String(s.total)} />
        <StatCard title="Negative share" value={`${((neg / tot) * 100).toFixed(1)}%`} sub={`${neg} of ${s.total}`} />
        <StatCard title="WoW volume" value={`${wow >= 0 ? "+" : ""}${wow.toFixed(1)}%`} sub="last 7d vs prior 7d" />
        <StatCard title="Correction accuracy" value={acc?.accuracy != null ? `${(acc.accuracy * 100).toFixed(0)}%` : "—"} sub={acc ? `${acc.correct}/${acc.reviewed} reviewed` : "no corrections yet"} />
      </div>
      {trends.length > 0 && (
        <Card className="mt-4">
          <CardHeader><CardTitle>Volume trends</CardTitle><CardDescription>daily sentiment counts · trailing 30 days · cached</CardDescription></CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={trends}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} minTickGap={24} />
                <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
                <Tooltip />
                <Legend />
                <Area type="monotone" dataKey="positive" stackId="1" stroke="#10b981" fill="#10b981" fillOpacity={0.4} />
                <Area type="monotone" dataKey="neutral" stackId="1" stroke="#f59e0b" fill="#f59e0b" fillOpacity={0.4} />
                <Area type="monotone" dataKey="negative" stackId="1" stroke="#ef4444" fill="#ef4444" fillOpacity={0.4} />
              </AreaChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      )}
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Sentiment breakdown</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            {(["positive", "neutral", "negative"] as const).map((k) => {
              const v = s.by_sentiment?.[k] || 0;
              const pct = Math.round((v / tot) * 100);
              const bar = k === "positive" ? "bg-emerald-500" : k === "negative" ? "bg-red-500" : "bg-amber-400";
              return (
                <div key={k}>
                  <div className="mb-1 flex justify-between text-xs"><span className="capitalize">{k}</span><span className="text-muted-foreground">{v} · {pct}%</span></div>
                  <div className="h-2 overflow-hidden rounded-full bg-secondary"><div className={`h-full rounded-full ${bar}`} style={{ width: `${pct}%` }} /></div>
                </div>
              );
            })}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Top topics</CardTitle><CardDescription>fixed taxonomy · delivery / pricing / support / quality</CardDescription></CardHeader>
          <CardContent className="space-y-3">
            {Object.entries(s.by_topic || {}).map(([k, v]) => (
              <div key={k}>
                <div className="mb-1 flex justify-between text-xs"><span>{k}</span><span className="text-muted-foreground">{String(v)}</span></div>
                <div className="h-2 overflow-hidden rounded-full bg-secondary"><div className="h-full rounded-full bg-primary" style={{ width: `${(Number(v) / maxTopic) * 100}%` }} /></div>
              </div>
            ))}
            <div className="flex items-center gap-2 pt-1 text-xs text-muted-foreground"><WowIcon className="size-3" /> WoW delta {(s.wow_volume_delta * 100).toFixed(1)}%</div>
          </CardContent>
        </Card>
      </div>
      <Card className="mt-4">
        <CardHeader><CardTitle>Emerging clusters</CardTitle><CardDescription>open topic discovery · sBERT + HDBSCAN · runs after imports</CardDescription></CardHeader>
        <CardContent>
          {clusters.length === 0 ? (
            <p className="text-sm text-muted-foreground">No clusters yet — need 10+ reviews and embeddings available. Fixed-taxonomy topics above always work offline.</p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {clusters.slice(-8).map((c: any) => (
                <div key={c.id} className="rounded-lg border p-3 text-xs">
                  <p className="font-medium">Cluster {c.id} · {c.size} reviews · {(c.neg_share * 100).toFixed(0)}% neg</p>
                  <div className="mt-1 flex flex-wrap gap-1">{(c.top_terms || []).map((t: string) => <Badge key={t} variant="secondary">{t}</Badge>)}</div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
      {(s.trending_terms?.length > 0) && (
        <Card className="mt-4">
          <CardHeader><CardTitle>Trending terms</CardTitle><CardDescription>top tokens from recent reviews</CardDescription></CardHeader>
          <CardContent className="flex flex-wrap gap-2">{s.trending_terms.map((t: string) => <Badge key={t} variant="secondary">{t}</Badge>)}</CardContent>
        </Card>
      )}
    </PageShell>
  );
}
