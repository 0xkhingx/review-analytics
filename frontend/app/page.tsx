import Link from "next/link";
import { ArrowRight, BarChart3, Search, Upload } from "lucide-react";
import { PageShell } from "../components/chrome";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../components/ui/card";

const steps = [
  { icon: Upload, title: "1. Upload", text: "CSV/JSON with validation, row caps, and per-row error capture." },
  { icon: BarChart3, title: "2. Classify", text: "TF-IDF sentiment + fixed topic taxonomy, async via workers." },
  { icon: Search, title: "3. Explore", text: "Full-text search, filters, cached trend aggregates, narrative." },
];

export default function Home() {
  return (
    <PageShell active="/" title="Review Intelligence" description="Customer review analytics: upload → classify → dashboard.">
      <div className="grid gap-4 md:grid-cols-3">
        {steps.map((s) => (
          <Card key={s.title}>
            <CardHeader>
              <s.icon className="size-5 text-primary" />
              <CardTitle className="mt-2">{s.title}</CardTitle>
            </CardHeader>
            <CardContent>
              <CardDescription>{s.text}</CardDescription>
            </CardContent>
          </Card>
        ))}
      </div>
      <Link href="/upload" className="mt-6 inline-flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90">
        Start with an upload <ArrowRight className="size-4" />
      </Link>
    </PageShell>
  );
}
