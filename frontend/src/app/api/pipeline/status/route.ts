import { NextResponse } from "next/server";
import { getPipelineStatus } from "@/lib/api";

export const dynamic = "force-dynamic";

export async function GET() {
  try {
    const pipeline = await getPipelineStatus();
    const status = process.env.PUBLIC_WEB_ENABLED === "true" ? {
      collector_enabled: pipeline.collector_enabled,
      last_collect_at: pipeline.last_collect_at,
      collectors: pipeline.collectors,
    } : pipeline;
    return NextResponse.json(status, {
      headers: { "Cache-Control": "no-store" },
    });
  } catch {
    return NextResponse.json({ error: "Pipeline status unavailable" }, { status: 503 });
  }
}
