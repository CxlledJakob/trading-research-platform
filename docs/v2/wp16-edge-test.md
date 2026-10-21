# V2 · WP16 Edge-/Null-Test

Stand: 21.10.2026. Grundlage: Masterplan V2 („Edge/Null Test: randomization/permutation baseline“), Fachkonzept V2 Abschnitt 5 und das technische Konzept („Edge-Test baut eine explizite Nullverteilung auf“). Die Methode war in WP00 offen und ist hier festgelegt. Der Test ist kein Urteil „signifikant“.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Null | Jede geschlossene Position behält ihren Betrag. Jede Ziehung gibt ihr zufällig ein Vorzeichen, beide Seiten gleich wahrscheinlich. Verglichen wird die Summe der echten Nettobeträge |
| Trades | Derselbe empfohlene Kandidat auf dem Fenster der Suche wie bei Monte Carlo. Mindestens zwei geschlossene Positionen. Der gesperrte Test bleibt zu |
| Umfang | 5.000 Ziehungen, fest, synchron, einmal gespeichert. Der Seed ist der des Laufs, sonst 0 |

Abgeleitete Regeln:

- Eine Position läuft von flach bis wieder flach. Eine am Ende noch offene Position zählt nicht. Das Startkapital ist das des Backtests.
- Das echte Ergebnis ist das Startkapital plus die Summe der ursprünglichen Nettobeträge. Ein Zufallslauf ist mindestens so gut, wenn sein Endkapital mindestens so hoch ist. Gleichstände zählen mit.
- Der Anteil ist diese Anzahl geteilt durch 5.000. Er wird gezeigt, nicht als Signifikanz bezeichnet.
- Quantile der Null sind Minimum, 5 %, Median, 95 % und Maximum des Endkapitals. Zehn gleich breite Klassen. Liegen alle Werte gleich, bleibt eine Klasse.
- Der Lauf legt keinen neuen Backtest an. Ein zweiter Klick liefert das gespeicherte Ergebnis.

## Backend

| Teil | Datei | Inhalt |
|---|---|---|
| Null | `domain/research/edge.py` | `randomize` |
| Anwendungsfall | `application/optimizer.py` | `edge_test` auf dem Suchfenster des empfohlenen Kandidaten |
| Speicherung | `infrastructure/storage/schema.py`, `optimizations.py` | Schema v12: `edge_candidate`, `edge_result`, `edge_error` |
| API | `api/dto.py`, `api/app.py` | `edge` am Lauf. `POST /optimizations/{id}/edge` |

## Frontend

| Teil | Datei | Inhalt |
|---|---|---|
| Typen | `services/optimizer.ts` | `EdgeTest`, `openEdge` |
| Oberfläche | `features/builder/OptimizerPanel.tsx`, `builder.css` | Button „Edge prüfen“, Anteil, Quantile der Null, Verteilung |

## Später

- Experimente, die diesen Test neben Walk-Forward und Monte Carlo vergleichen, bleiben WP17.

## Tests

- Backend: `uv run pytest -q`. Neu sind `tests/unit/test_edge.py`, der API-Lauf des empfohlenen Kandidaten und die Migration v11 nach v12.
- Frontend: `npm test -- --run`, `npm run build`.
- V1 unverändert. Der Test schreibt keinen Backtest-Lauf.
