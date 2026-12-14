"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useRef } from "react";
import { Activity, ChevronDown, Menu } from "lucide-react";
import { isPublicWebPath } from "@/lib/public-web";

const navigation = [
  { label: "Home", links: [{ href: "/", label: "Home" }] },
  { label: "Whales", links: [
    { href: "/whale-alerts", label: "Moves" },
    { href: "/traders", label: "Leaderboard" },
    { href: "/rankings", label: "Smart Money" },
  ] },
  { label: "Market", links: [
    { href: "/insights", label: "Live Read" },
    { href: "/briefs", label: "Brief Archive" },
    { href: "/liquidations", label: "Liquidations" },
  ] },
  { label: "Alerts", links: [{ href: "/alerts", label: "Alerts" }] },
  { label: "Labs", links: [
    { href: "/scorecard", label: "Signal Scorecard" },
    { href: "/performance", label: "Paper Portfolio" },
  ] },
];

function isActive(pathname: string, href: string) {
  return pathname === href || (href !== "/" && href !== "/traders" && pathname.startsWith(`${href}/`));
}

function Navigation({ pathname, prefetch, onNavigate, publicWeb }: {
  pathname: string;
  prefetch?: boolean;
  onNavigate?: () => void;
  publicWeb: boolean;
}) {
  return navigation.map(group => {
    const groupActive = group.links.some(link => isActive(pathname, link.href));
    const links = group.links.filter(link => !publicWeb || isPublicWebPath(link.href)).map(link => (
      <Link key={link.href} href={link.href} prefetch={prefetch} onClick={onNavigate}
        aria-current={isActive(pathname, link.href) ? "page" : undefined}
        className="flex min-h-11 items-center rounded-lg px-3 py-2 text-sm text-text-muted hover:bg-bg-elevated hover:text-text-primary aria-[current=page]:bg-accent/10 aria-[current=page]:text-accent lg:min-h-0">
        {link.label}
      </Link>
    ));
    if (!links.length) return null;
    return links.length === 1 ? <div key={group.label}>{links}</div> : (
      <details key={group.label} open={groupActive} className="group">
        <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between rounded-lg px-3 py-2 text-sm font-medium text-text-primary hover:bg-bg-elevated lg:min-h-0">
          {group.label}
          <ChevronDown aria-hidden="true" className="size-4 text-text-muted transition-transform group-open:rotate-180" />
        </summary>
        <div className="ml-3 border-l border-border pl-2">{links}</div>
      </details>
    );
  });
}

export function Sidebar({ prefetch, publicWeb = false }: { prefetch?: boolean; publicWeb?: boolean }) {
  const pathname = usePathname();
  const mobileMenu = useRef<HTMLDetailsElement>(null);
  const current = navigation.flatMap(group => group.links).find(link => isActive(pathname, link.href));
  return (
    <>
      <details ref={mobileMenu} className="sticky top-0 z-40 border-b border-border bg-bg-surface lg:hidden">
        <summary className="flex min-h-11 cursor-pointer list-none items-center gap-2 px-4 py-3 text-sm font-semibold focus-visible:outline focus-visible:outline-accent">
          <Menu aria-hidden="true" className="size-5" /> HyperPulse menu
          {current ? <span className="ml-auto text-xs font-normal text-text-muted">{current.label}</span> : null}
        </summary>
        <nav aria-label="Mobile navigation" className="max-h-[calc(100dvh-4rem)] space-y-1 overflow-y-auto overscroll-contain px-3 pb-3">
          <Navigation pathname={pathname} prefetch={prefetch} publicWeb={publicWeb} onNavigate={() => mobileMenu.current?.removeAttribute("open")} />
        </nav>
      </details>
      <aside className="fixed left-0 top-0 z-40 hidden h-dvh w-[220px] flex-col border-r border-border bg-bg-surface lg:flex">
        <div className="border-b border-border px-5 py-5">
          <Link href="/" prefetch={prefetch} className="flex items-center gap-2.5">
            <span className="flex size-8 items-center justify-center rounded-lg bg-accent text-bg-primary">
              <Activity aria-hidden="true" className="size-4" />
            </span>
            <span className="font-semibold text-text-primary">HyperPulse</span>
          </Link>
        </div>
        <nav aria-label="Desktop navigation" className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
          <Navigation pathname={pathname} prefetch={prefetch} publicWeb={publicWeb} />
        </nav>
      </aside>
    </>
  );
}
