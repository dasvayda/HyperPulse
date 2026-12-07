"use client";

import { useEffect, useState } from "react";

export function LocalDateTime({ value, dateOnly = false }: { value?: string | null; dateOnly?: boolean }) {
  const [local, setLocal] = useState(false);
  useEffect(() => setLocal(true), []);
  const date = value ? new Date(value) : null;
  if (!date || !Number.isFinite(date.getTime())) return <>Unavailable</>;

  const label = new Intl.DateTimeFormat(local ? undefined : "en-GB", {
    year: "numeric", month: "short", day: "numeric",
    ...(dateOnly ? {} : { hour: "2-digit", minute: "2-digit", timeZoneName: "short" }),
    ...(local ? {} : { timeZone: "UTC" }),
  }).format(date);
  return <time dateTime={date.toISOString()} title={date.toISOString()}>{label}</time>;
}
