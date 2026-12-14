import { DashboardLayout } from "@/components/layout/DashboardLayout";

export const dynamic = "force-dynamic";

export default function PrivacyPage() {
  const operator = process.env.PUBLIC_OPERATOR_NAME;
  const contact = process.env.PUBLIC_SUPPORT_EMAIL;
  return <DashboardLayout>
    <article className="mx-auto max-w-2xl space-y-5 text-sm leading-relaxed text-text-muted">
      <h1 className="text-2xl font-semibold text-text-primary">Privacy and data use</h1>
      {operator && contact ? <p>HyperPulse is operated by {operator}. For privacy questions or requests,
        contact <a className="text-accent underline" href={`mailto:${contact}`}>{contact}</a>.</p> :
        <p>Preview notice. The operator and privacy contact will appear here before public launch.</p>}
      <section className="space-y-2">
        <h2 className="font-semibold text-text-primary">Market and wallet data</h2>
        <p>HyperPulse uses public Hyperliquid market data and tracks selected wallet addresses, positions and fills.
          Wallet addresses can be linked to public activity. Browsing the site requires no wallet connection or private key.</p>
      </section>
      <section className="space-y-2">
        <h2 className="font-semibold text-text-primary">Browsing and alerts</h2>
        <p>The hosting service handles network requests and operational logs. HyperPulse uses request information to
          limit abuse. Joining a Telegram channel takes place in Telegram under its own privacy policy.</p>
        <p>Preferences you save on the alerts page are stored in your browser and can be cleared there.</p>
      </section>
    </article>
  </DashboardLayout>;
}
