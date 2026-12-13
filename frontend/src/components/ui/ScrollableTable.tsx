"use client";

import clsx from "clsx";
import { useEffect, useRef, useState, type ReactNode } from "react";

export function ScrollableTable({ children, className }: { children: ReactNode; className?: string }) {
  const wrapper = useRef<HTMLDivElement>(null);
  const table = useRef<HTMLTableElement>(null);
  const [overflowing, setOverflowing] = useState(false);

  useEffect(() => {
    const container = wrapper.current;
    const content = table.current;
    if (!container || !content) return;
    const measure = () => setOverflowing(content.offsetWidth > container.clientWidth);
    const observer = new ResizeObserver(measure);
    observer.observe(container);
    observer.observe(content);
    measure();
    return () => observer.disconnect();
  }, []);

  return (
    <div ref={wrapper} tabIndex={overflowing ? 0 : undefined}
      role={overflowing ? "region" : undefined}
      aria-label={overflowing ? "Horizontally scrollable data table" : undefined}
      className={clsx("max-w-full min-w-0 overflow-x-auto rounded-xl border border-border bg-bg-surface focus-visible:outline-2 focus-visible:outline-accent", className)}>
      {overflowing ? (
        <p aria-hidden="true" className="sticky left-0 max-w-full border-b border-border px-2 py-1.5 text-xs text-text-muted sm:hidden">
          Swipe to see more columns →
        </p>
      ) : null}
      <table ref={table} className="w-full text-sm [&_:is(th,td)]:px-2">{children}</table>
    </div>
  );
}
