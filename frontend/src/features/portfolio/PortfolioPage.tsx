import { ManualBook } from "../accounts/ManualBook";

export function PortfolioPage() {
  return (
    <ManualBook
      account="portfolio"
      title="Portfolio"
      intro="Manuelles Portfolio. Das Guthaben startet bei 10.000 € und bleibt vom Paper Trading getrennt."
    />
  );
}
