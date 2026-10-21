# V2 · WP15 Monte Carlo

Stand: 21.10.2026. Grundlage: Masterplan V2 („Monte Carlo: trade bootstrap, distributions“), Fachkonzept V2 Abschnitt 5 und Master Context („trade-sequence Bootstrap/Reshuffling, target ~5,000“). Der Edge-Test bleibt WP16. Die Verteilung ist kein Signifikanztest.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Verfahren | Bootstrap mit Zurücklegen. Jede Simulation zieht so viele geschlossene Positionen, wie der Lauf hat. Das Netto ist der gespeicherte Betrag inklusive Kosten. Eine Umsortierung allein würde das Endkapital nicht ändern |
| Trades | Der empfohlene Kandidat auf dem Fenster der Suche. Bei 60/20/20 ist das der Train, ohne Holdout der ganze Zeitraum. Der gesperrte Test bleibt zu. Mindestens zwei geschlossene Positionen |
| Umfang | 5.000 Simulationen, fest. Einmal gespeichert. Der Seed ist der des Laufs, sonst 0 |

Abgeleitete Regeln, offen festgelegt:

- Eine Position läuft von flach bis wieder flach. Eine am Ende noch offene Position zählt nicht. Das Startkapital ist das des Backtests, 10.000 in der Instrumentwährung.
- Die Equity einer Ziehung ist das Startkapital plus die Summe der gezogenen Nettobeträge. Der maximale Drawdown ist der größte Rückgang vom bisherigen Hoch, als Anteil dieses Hochs.
- Verlust heißt: das Endkapital liegt unter dem Startkapital. Die Wahrscheinlichkeit ist der Anteil solcher Ziehungen.
- Quantile sind Minimum, 5 %, Median, 95 % und Maximum, linear zwischen dem ersten und dem letzten Wert der sortierten Stichprobe.
- Das Endkapital wird in zehn gleich breite Klassen gelegt. Liegen alle Werte gleich, bleibt eine Klasse.
- Der Lauf legt keinen neuen Backtest an. Ein zweiter Klick liefert das gespeicherte Ergebnis.

## Backend

| Teil | Datei | Inhalt |
|---|---|---|
| Stichprobe | `domain/research/montecarlo.py` | `bootstrap` |
| Anwendungsfall | `application/optimizer.py` | `monte_carlo`: ein Lauf des empfohlenen Kandidaten auf dem Suchfenster, dann die Stichprobe |
| Speicherung | `infrastructure/storage/schema.py`, `optimizations.py` | Schema v11: `monte_candidate`, `monte_result`, `monte_error` |
| API | `api/dto.py`, `api/app.py` | `monte_carlo` am Lauf. `POST /optimizations/{id}/monte-carlo` |

## Frontend

| Teil | Datei | Inhalt |
|---|---|---|
| Typen | `services/optimizer.ts` | `MonteCarlo`, `openMonteCarlo` |
| Oberfläche | `features/builder/OptimizerPanel.tsx`, `builder.css` | Button „Monte Carlo prüfen“, Quantile von Endkapital und Drawdown, Verteilung des Endkapitals |

## Später

- Der Edge-Test gegen eine Nullhypothese bleibt ein eigenes Arbeitspaket und heißt nicht Signifikanz dieser Stichprobe.

## Tests

- Backend: `uv run pytest -q`. Neu sind `tests/unit/test_montecarlo.py`, der API-Lauf des empfohlenen Kandidaten und die Migration v10 nach v11.
- Frontend: `npm test -- --run`, `npm run build`.
- V1 unverändert. Die Stichprobe schreibt keinen Backtest-Lauf.
