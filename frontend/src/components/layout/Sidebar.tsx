"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useRef } from "react";
import clsx from "clsx";
import {
  Home,
  Bell,
  Users,
  Flame,
  Activity,
  Settings,
  Brain,
  BookOpen,
  Trophy,
  Send,
  ChartNoAxesCombined,
  Menu,
} from "lucide-react";

const NAV_ITEMS = [
  { href: "/", label: "Home", icon: Home },
  { href: "/whale-alerts", label: "Whale Alerts", icon: Bell },
  { href: "/traders", label: "Ranking", icon: Trophy },
  { href: "/rankings", label: "Smart Money", icon: Users },
  { href: "/insights", label: "AI Insights", icon: Brain },
  { href: "/briefs", label: "Market Briefs", icon: BookOpen },
  { href: "/scorecard", label: "Signal Scorecard", icon: ChartNoAxesCombined },
  { href: "/performance", label: "Paper Portfolio", icon: ChartNoAxesCombined },
  { href: "/liquidations", label: "Liquidations", icon: Flame },
  { href: "/alerts", label: "Alerts", icon: Send },
];

const SECONDARY_ITEMS = [
  { href: "/activity", label: "Activity", icon: Activity, disabled: true },
  { href: "/settings", label: "Settings", icon: Settings, disabled: true },
];

function isActive(pathname: string, href: string) {
  // Ranking highlights only the list, while section links include subpages.
  return pathname === href || (href !== "/" && href !== "/traders" && pathname.startsWith(`${href}/`));
}

export function Sidebar({ prefetch }: { prefetch?: boolean }) {
  const pathname = usePathname();
  const mobileMenu = useRef<HTMLDetailsElement>(null);

  return (
    <>
    <details ref={mobileMenu} className="border-b border-border bg-bg-surface lg:hidden">
      <summary className="flex cursor-pointer list-none items-center gap-2 px-4 py-3 text-sm font-semibold focus-visible:outline focus-visible:outline-accent">
        <Menu aria-hidden="true" className="size-5" /> HyperPulse menu
      </summary>
      <nav aria-label="Mobile navigation" className="grid grid-cols-2 gap-1 px-3 pb-3">
        {NAV_ITEMS.map(({ href, label }) => (
          <Link key={href} href={href} prefetch={prefetch} aria-current={isActive(pathname, href) ? "page" : undefined}
            onClick={() => mobileMenu.current?.removeAttribute("open")}
            className="rounded-lg px-3 py-2.5 text-sm text-text-muted aria-[current=page]:text-accent hover:bg-bg-elevated">
            {label}
          </Link>
        ))}
      </nav>
    </details>
    <aside className="fixed left-0 top-0 z-40 hidden h-dvh w-[220px] flex-col border-r border-border bg-bg-surface lg:flex">
      <div className="px-5 py-5 border-b border-border">
        <Link href="/" prefetch={prefetch} className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-accent flex items-center justify-center">
            <Activity className="w-4 h-4 text-bg-primary" />
          </div>
          <span className="font-semibold text-text-primary text-base">
            HyperPulse
          </span>
        </Link>
      </div>

      <nav aria-label="Desktop navigation" className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
          const active = isActive(pathname, href);
          return (
            <Link
              key={href}
              href={href}
              prefetch={prefetch}
              aria-current={active ? "page" : undefined}
              className={clsx(
                "flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors relative",
                active
                  ? "text-accent bg-accent/5"
                  : "text-text-muted hover:text-text-primary hover:bg-bg-elevated",
              )}
            >
              {active && (
                <span className="absolute left-0 top-1/2 -translate-y-1/2 w-0.5 h-5 bg-accent rounded-r" />
              )}
              <Icon className="w-4 h-4" />
              {label}
            </Link>
          );
        })}

        <div className="pt-4 mt-4 border-t border-border">
          <p className="px-3 mb-2 text-xs text-text-dim uppercase tracking-wider">
            More
          </p>
          {SECONDARY_ITEMS.map(({ href, label, icon: Icon, disabled }) => (
            <span
              key={href}
              className={clsx(
                "flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium",
                disabled
                  ? "text-text-dim cursor-not-allowed opacity-50"
                  : "text-text-muted",
              )}
            >
              <Icon className="w-4 h-4" />
              {label}
            </span>
          ))}
        </div>
      </nav>

      <div className="px-4 py-4 border-t border-border">
        <div className="rounded-lg bg-bg-elevated border border-border px-3 py-2.5">
          <p className="text-xs text-text-muted">Phase 2</p>
          <p className="text-xs text-accent mt-0.5">AI + rankings live</p>
        </div>
      </div>
    </aside>
    </>
  );
}
