import { PageHeader } from "../../components/PageHeader";
import { GroupHead, HeatTile } from "./BoardParts";
import { collectionCounts, groupRows } from "./boardView";
import { FocusCard } from "./FocusCard";
import { useWatchBoard } from "./useWatchBoard";
import { WatchToolbar } from "./WatchToolbar";
import "./watchlist.css";

export function HeatmapPage() {
  const board = useWatchBoard();
  const { prefs, focused } = board;
  const groups = groupRows(board.visible, prefs.grouping);

  return (
    <section className="page watchlist-page">
      <PageHeader
        title="Heatmap"
        intro="Alle Titel nach Performance im gewählten Zeitraum. Ein Klick öffnet die Fokus-Karte, ✕ oder Esc schließt sie."
      />
      <WatchToolbar
        prefs={prefs}
        onPrefs={board.setPrefs}
        query={board.query}
        onQuery={board.setQuery}
        showFields={false}
        collections={board.collections}
        counts={collectionCounts(board.rows)}
        onCollection={board.saveCollection}
        onDropCollection={board.dropCollection}
      />
      {board.message ? <p className="watchlist-message">{board.message}</p> : null}
      <div className={`watch-layout${focused ? " with-focus" : ""}${board.loading ? " is-loading" : ""}`}>
        {groups.length > 0 ? (
          <div className="ui-card heat-board">
            {groups.map((group) => (
              <section key={group.key} className="heat-group">
                <GroupHead group={group} prefs={prefs} />
                <div className="heat-grid">
                  {group.rows.map((row) => (
                    <HeatTile
                      key={row.asset_id}
                      row={row}
                      labels={board.labels}
                      on={row.asset_id === focused?.asset_id}
                      onPick={board.toggleFocus}
                    />
                  ))}
                </div>
              </section>
            ))}
          </div>
        ) : (
          <div />
        )}
        {focused ? (
          <FocusCard
            row={focused}
            rows={board.rows}
            prefs={prefs}
            onClose={board.closeFocus}
            onTaxonomy={board.saveTaxonomy}
            labels={board.labels}
            collections={board.collections}
            onLabel={board.saveLabel}
            onDropLabel={board.dropLabel}
            onLabelMembership={board.saveLabelMembership}
            onCollectionMembership={board.saveCollectionMembership}
          />
        ) : null}
      </div>
    </section>
  );
}
