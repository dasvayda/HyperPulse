import Link from "next/link";
import type { Metadata } from "next";
import { DashboardLayout } from "@/components/layout/DashboardLayout";
import { siteUrl } from "@/lib/publications";

export function generateMetadata(): Metadata {
  const origin = siteUrl();
  return { metadataBase: origin ? new URL(origin) : undefined };
}

export default function BriefsLayout({ children }: { children: React.ReactNode }) {
  const header = (
    <header className="border-b border-border">
      <nav aria-label="Market brief navigation" className="mx-auto flex max-w-3xl flex-wrap items-center gap-x-6 gap-y-3 px-4 py-5 sm:px-6">
        <Link href="/briefs" className="text-sm text-accent">Market briefs</Link>
        <Link href="/briefs/methodology" className="text-sm text-text-muted">How we analyse</Link>
        <Link href="/insights" prefetch={false} className="text-sm text-accent">Live insights →</Link>
      </nav>
    </header>
  );

  return <DashboardLayout header={header} prefetchNavigation={false}>
    <div className="mx-auto max-w-3xl pt-4 sm:pt-8">
      {children}
      <footer className="mt-10 border-t border-border py-6 text-sm text-text-muted">
        HyperPulse · Hyperliquid intelligence from a tracked wallet sample.
      </footer>
    </div>
  </DashboardLayout>;
}
