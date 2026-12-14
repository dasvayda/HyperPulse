import Link from "next/link";
import { Sidebar } from "./Sidebar";
import { Header } from "./Header";

export function DashboardLayout({ children, contentClassName = "", header, prefetchNavigation }: {
  children: React.ReactNode;
  contentClassName?: string;
  header?: React.ReactNode;
  prefetchNavigation?: boolean;
}) {
  const publicWeb = process.env.PUBLIC_WEB_ENABLED === "true";
  return (
    <div className="min-h-screen bg-bg-primary">
      <Sidebar prefetch={prefetchNavigation} publicWeb={publicWeb} />
      <div className="flex min-h-screen min-w-0 flex-col lg:ml-[220px]">
        {header ?? <Header publicWeb={publicWeb} />}
        <main className={`min-w-0 flex-1 p-4 sm:p-6 ${contentClassName}`}>{children}</main>
        {publicWeb && <footer className="flex flex-wrap gap-4 border-t border-border px-4 py-4 text-sm text-text-muted sm:px-6">
          <Link href="/privacy">Privacy</Link>
          <Link href="/terms">Terms and data limits</Link>
        </footer>}
      </div>
    </div>
  );
}
