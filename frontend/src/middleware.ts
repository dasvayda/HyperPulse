import { NextResponse, type NextRequest } from "next/server";
import { matchesBetaLogin } from "./lib/beta-access";
import { isArchivePath, isPublicWebPath, takePublicRead } from "./lib/public-web";

export async function middleware(request: NextRequest) {
  const path = request.nextUrl.pathname;
  const publicWeb = process.env.PUBLIC_WEB_ENABLED === "true";
  if (publicWeb && isPublicWebPath(path)) {
    if (!process.env.BETA_API_TOKEN || !process.env.PUBLIC_OPERATOR_NAME?.trim() ||
      !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(process.env.PUBLIC_SUPPORT_EMAIL ?? "")) {
      return new NextResponse("Public data is temporarily unavailable.", { status: 503 });
    }
    if (request.method !== "GET" && request.method !== "HEAD") {
      return new NextResponse(null, { status: 405, headers: { Allow: "GET, HEAD" } });
    }
    const client = process.env.RAILWAY_ENVIRONMENT_ID ? request.headers.get("x-real-ip") : null;
    const retryAfter = takePublicRead(client);
    if (retryAfter) {
      return new NextResponse("Too many requests. Try again shortly.", {
        status: 429, headers: { "Retry-After": String(retryAfter), "Cache-Control": "no-store" },
      });
    }
    return NextResponse.next();
  }
  if (isArchivePath(path)) return NextResponse.next();
  if (!publicWeb && process.env.BETA_ACCESS_ENABLED !== "true") return NextResponse.next();
  const headers = { "Cache-Control": "private, no-store", Vary: "Authorization" };
  const password = process.env.BETA_ACCESS_PASSWORD;
  if (!password || !process.env.BETA_API_TOKEN) {
    return new NextResponse("Beta access is not configured", { status: 503, headers });
  }
  if (!(await matchesBetaLogin(request.headers.get("authorization"), password))) {
    return new NextResponse("Beta access required", {
      status: 401,
      headers: { ...headers, "WWW-Authenticate": 'Basic realm="HyperPulse Beta", charset="UTF-8"' },
    });
  }
  const response = NextResponse.next();
  response.headers.set("Cache-Control", headers["Cache-Control"]);
  response.headers.append("Vary", "Authorization");
  return response;
}

export const config = { matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"] };
