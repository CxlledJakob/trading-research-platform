import { ManualBook } from "../accounts/ManualBook";

export function PaperPage() {
  return (
    <ManualBook
      account="paper"
      title="Paper Trading"
      intro="Manuelles Paper Trading. Das Guthaben startet bei 10.000 € und bleibt vom Portfolio getrennt."
    />
  );
}
