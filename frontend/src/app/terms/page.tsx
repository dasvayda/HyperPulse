import { DashboardLayout } from "@/components/layout/DashboardLayout";

export const dynamic = "force-dynamic";

export default function TermsPage() {
  const contact = process.env.PUBLIC_SUPPORT_EMAIL;
  return <DashboardLayout>
    <article className="mx-auto max-w-2xl space-y-5 text-sm leading-relaxed text-text-muted">
      <h1 className="text-2xl font-semibold text-text-primary">Terms and data limits</h1>
      <p>HyperPulse provides market information, analysis and alerts for general information.
        It does not give investment advice, place orders or manage funds.</p>
      <p>Whale and watched liquidation figures cover a tracked sample. Delayed, partial or unavailable information
        can omit relevant events. AI-assisted text and rule-based signals can be wrong. Check prices and positions
        with the exchange before acting.</p>
      <p>Paper Portfolio is experimental. It uses simulated fills, estimated costs and historical inputs.
        Its results do not predict future returns.</p>
      {contact && <p>Report a data error or service issue to <a className="text-accent underline"
        href={`mailto:${contact}`}>{contact}</a>.</p>}
    </article>
  </DashboardLayout>;
}
