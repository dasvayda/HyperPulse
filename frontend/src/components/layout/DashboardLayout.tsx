import { Sidebar } from "./Sidebar";
import { Header } from "./Header";

export function DashboardLayout({ children, contentClassName = "", header, prefetchNavigation }: {
  children: React.ReactNode;
  contentClassName?: string;
  header?: React.ReactNode;
  prefetchNavigation?: boolean;
}) {
  return (
    <div className="min-h-screen bg-bg-primary">
      <Sidebar prefetch={prefetchNavigation} />
      <div className="flex min-h-screen min-w-0 flex-col lg:ml-[220px]">
        {header ?? <Header />}
        <main className={`min-w-0 flex-1 p-4 sm:p-6 ${contentClassName}`}>{children}</main>
      </div>
    </div>
  );
}
