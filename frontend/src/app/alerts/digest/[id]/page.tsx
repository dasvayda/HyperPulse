import Link from "next/link";
import type { Metadata } from "next";
import { DashboardLayout } from "@/components/layout/DashboardLayout";
import { BetaVisit } from "@/components/ui/BetaVisit";
import { LocalDateTime } from "@/components/ui/LocalDateTime";
import { ApiError, fetchApi } from "@/lib/api";

export const dynamic = "force-dynamic";
export const metadata: Metadata = {
  title: "Session recap | HyperPulse",
  robots: { index: false, follow: false },
};

interface Digest {
  id: string;
  label: string;
  as_of: string;
  expires_at: string;
  items: {
    kind: string;
    asset: string;
    headline: string;
    detail: string;
    link: string;
    observed_at: string | null;
    observed_from: string | null;
    references: { label: string; href: string }[];
  }[];
}

export default async function SessionRecapPage({ params, searchParams }: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ from?: string }>;
}) {
  const [{ id }, query] = await Promise.all([params, searchParams]);
  let temporaryError = false;
  const recap = /^\d{4}-\d{2}-\d{2}-(asia|us)$/.test(id)
    ? await fetchApi<Digest>(`/api/v2/alerts/digest/${id}`, { cache: "no-store" }).catch(error => {
        temporaryError = !(error instanceof ApiError && error.status === 404);
        return null;
      })
    : null;

  return <DashboardLayout>
    <article className="mx-auto max-w-2xl space-y-5">
      <header>
        <Link href="/alerts" className="text-sm text-accent hover:underline">← Alerts</Link>
        <h1 className="mt-3 text-2xl font-semibold">Session recap</h1>
        {recap ? <p className="mt-2 text-sm text-text-muted">{recap.label} · Published <LocalDateTime value={recap.as_of} /></p> : null}
      </header>
      {recap ? <>
        <p className="text-sm leading-relaxed text-text-muted">Recorded at publication. Whale and liquidation observations cover tracked wallets.</p>
        <ol className="divide-y divide-border rounded-xl border border-border bg-bg-surface">
          {recap.items.map((item, index) => <li key={`${item.kind}:${item.asset}:${index}`} className="space-y-2 p-4 sm:p-5">
            <h2 className="break-words font-semibold">{item.headline}</h2>
            <p className="text-sm leading-relaxed text-text-muted">{item.detail}</p>
            {item.references.length ? <ul className="space-y-1 text-sm">
              {item.references.map(reference => <li key={reference.href}>
                <Link href={reference.href} className="text-accent hover:underline">{reference.label}</Link>
              </li>)}
            </ul> : null}
            <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 text-xs">
              {item.observed_at ? <span className="text-text-muted">
                {item.observed_from ? <><LocalDateTime value={item.observed_from} /> – </> : null}
                <LocalDateTime value={item.observed_at} />
              </span> : null}
              <Link className="text-accent hover:underline" href={item.link}>View market details →</Link>
            </div>
          </li>)}
        </ol>
        <p className="text-xs text-text-muted">Available until <LocalDateTime value={recap.expires_at} />.</p>
        {process.env.BETA_METRICS_ENABLED === "true" ? <BetaVisit event={query.from === "telegram" ? "telegram_digest" : "digest_view"} subject={recap.id} /> : null}
      </> : <div className="space-y-3 rounded-xl border border-border bg-bg-surface p-5">
        <p>{temporaryError ? "The recap is temporarily unavailable." : "This recap has expired or is unavailable."}</p>
        <Link href="/insights" className="text-sm text-accent hover:underline">Read the latest market insights →</Link>
      </div>}
    </article>
  </DashboardLayout>;
}
