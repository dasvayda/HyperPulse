const publicPages = new Set(["/", "/alerts", "/insights", "/liquidations", "/privacy", "/terms", "/api/pipeline/status"]);

export function isArchivePath(path: string): boolean {
  return path === "/briefs" || path.startsWith("/briefs/") || path === "/robots.txt" || path === "/sitemap.xml";
}

export function isPublicWebPath(path: string): boolean {
  return isArchivePath(path) || publicPages.has(path) || /^\/alerts\/digest\/\d{4}-\d{2}-\d{2}-(asia|us)$/.test(path);
}

export function publicTelegramUrl(value: string | undefined): string | undefined {
  if (!value) return;
  try {
    const url = new URL(value.trim());
    if (url.origin === "https://t.me" && !url.username && !url.password &&
      !url.search && !url.hash && /^\/[A-Za-z][A-Za-z0-9_]{4,31}\/?$/.test(url.pathname) &&
      !url.pathname.toLowerCase().startsWith("/joinchat")) return url.href;
  } catch { /* Invalid launch configuration must not produce a join link. */ }
}

const windowMs = 60_000;
const budgets = new Map<string, number>();
let currentWindow = -1;
let requests = 0;

export function takePublicRead(client: string | null, now = Date.now()): number {
  const window = Math.floor(now / windowMs);
  if (window !== currentWindow) {
    currentWindow = window;
    requests = 0;
    budgets.clear();
  }
  const key = client && /^[\da-f:.]{2,45}$/i.test(client) ? client : "unknown";
  const count = budgets.get(key) ?? 0;
  if (requests >= 900 || count >= (key === "unknown" ? 180 : 90)) {
    return Math.ceil(((window + 1) * windowMs - now) / 1000);
  }
  requests++;
  budgets.set(key, count + 1);
  return 0;
}
