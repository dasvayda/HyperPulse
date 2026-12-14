"use client";

import { useEffect, useState } from "react";

const key = "hyperpulse.alert-filters.v1";
const fields = ["asset", "watch", "type", "min"];

export function AlertPreferences() {
  const [saved, setSaved] = useState("");
  const [notice, setNotice] = useState("");
  useEffect(() => {
    try { setSaved(localStorage.getItem(key) ?? ""); } catch { /* Browser storage is optional. */ }
  }, []);

  function save(button: HTMLButtonElement) {
    if (!button.form) return;
    const form = new FormData(button.form);
    const query = new URLSearchParams();
    for (const field of fields) {
      const value = form.get(field);
      if (typeof value === "string" && value.trim()) query.set(field, value.trim());
    }
    try {
      if (query.size) localStorage.setItem(key, query.toString());
      else localStorage.removeItem(key);
      setSaved(query.toString());
      setNotice(query.size ? "Saved on this device." : "Saved filters cleared.");
    } catch { setNotice("Browser storage is unavailable."); }
  }

  function clear() {
    try {
      localStorage.removeItem(key);
      setSaved("");
      setNotice("Saved filters cleared.");
    } catch { setNotice("Browser storage is unavailable."); }
  }

  return <div className="col-span-2 flex flex-wrap items-center gap-x-4 text-sm sm:w-full">
    <button type="button" className="min-h-11 text-accent" onClick={event => save(event.currentTarget)}>Save filters on this device</button>
    {saved && <>
      <a href={`/alerts?${new URLSearchParams(saved)}`} className="inline-flex min-h-11 items-center text-accent">Use saved filters</a>
      <button type="button" className="min-h-11 text-text-muted" onClick={clear}>Forget saved filters</button>
    </>}
    <span role="status" className="text-text-muted">{notice}</span>
  </div>;
}
