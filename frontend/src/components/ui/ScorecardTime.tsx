"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";

const Clock = createContext<{ zone: string; locale: string } | null>(null);

export function ScorecardTimeProvider({ timeZone, children }: { timeZone: string; children: ReactNode }) {
  const router = useRouter();
  const [clock, setClock] = useState<{ zone: string; locale: string } | null>(null);

  useEffect(() => {
    const { timeZone: zone, locale } = new Intl.DateTimeFormat().resolvedOptions();
    setClock({ zone, locale });
    if (zone !== timeZone) {
      const url = new URL(window.location.href);
      url.searchParams.set("time_zone", zone);
      url.searchParams.delete("offset");
      router.replace(`${url.pathname}?${url.searchParams}`, { scroll: false });
    }
  }, [router, timeZone]);

  return <Clock.Provider value={clock}>{children}</Clock.Provider>;
}

export function ScorecardTimeZone({ timeZone }: { timeZone: string }) {
  const clock = useContext(Clock);
  return <>
    <input type="hidden" name="time_zone" value={clock?.zone ?? timeZone} />
    <p className="mb-4 text-xs text-text-muted">Times and dates use your device time zone: {clock?.zone ?? "detecting…"}</p>
  </>;
}

export function ScorecardTime({ value }: { value: string }) {
  const clock = useContext(Clock);
  const date = new Date(value);
  const valid = !Number.isNaN(date.getTime());
  return <time dateTime={valid ? value : undefined}>
    {clock && valid ? new Intl.DateTimeFormat(clock.locale, {
      timeZone: clock.zone, year: "numeric", month: "2-digit", day: "2-digit",
      hour: "2-digit", minute: "2-digit", second: "2-digit", timeZoneName: "short",
    }).format(date) : "—"}
  </time>;
}
