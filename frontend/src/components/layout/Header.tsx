"use client";

import { Search } from "lucide-react";
import Link from "next/link";
import { DataFreshnessIndicator } from "@/components/ui/DataFreshnessIndicator";

export function Header({ publicWeb = false }: { publicWeb?: boolean }) {
  return (
    <header className="flex flex-wrap items-center justify-between gap-x-2 border-b border-border bg-bg-primary px-4 py-2 sm:gap-2 sm:px-6 sm:py-3 lg:sticky lg:top-0 lg:z-30 lg:bg-bg-primary/80 lg:backdrop-blur-md">
      {!publicWeb && <div className="flex min-w-0 flex-1 items-center gap-3 sm:max-w-md">
        <div className="relative min-w-0 flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-text-dim" />
          <input
            type="text"
            aria-label="Search traders and assets"
            placeholder="Search…"
            className="min-h-11 w-full rounded-lg border border-border bg-bg-surface py-2 pl-9 pr-2 text-base text-text-primary placeholder:text-text-muted focus:border-accent/50 focus:outline-none sm:min-h-0 sm:text-sm xl:pr-16"
          />
          <kbd className="absolute right-3 top-1/2 hidden -translate-y-1/2 rounded border border-border bg-bg-elevated px-1.5 py-0.5 text-xs text-text-dim xl:block">
            Ctrl K
          </kbd>
        </div>
      </div>}

      <div className="order-last w-full min-w-0 pt-1.5 empty:hidden sm:order-none sm:ml-auto sm:w-auto sm:pt-0">
        <DataFreshnessIndicator />
      </div>
      <div className="flex shrink-0 items-center gap-1 sm:gap-3">
        <span className="hidden xl:inline text-xs text-text-muted bg-bg-surface border border-border rounded-lg px-3 py-1.5">
          Hyperliquid Intelligence Platform
        </span>
        {publicWeb ? <Link href="/alerts" className="flex min-h-11 items-center rounded-full bg-accent px-3 text-sm font-medium text-bg-primary">Get alerts</Link> : <>
        <button className="min-h-11 whitespace-nowrap px-2 text-sm text-text-muted transition-colors hover:text-text-primary sm:min-h-0 sm:px-3 sm:py-1.5">
          Sign In
        </button>
        <button className="min-h-11 whitespace-nowrap rounded-full bg-accent px-3 text-sm font-medium text-bg-primary transition-colors hover:bg-accent/90 sm:min-h-0 sm:px-4 sm:py-1.5">
          Sign Up
        </button></>}
      </div>
    </header>
  );
}
