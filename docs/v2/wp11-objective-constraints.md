# V2 · WP11 Objective & Constraints

Stand: 20.10.2026. Grundlage: Masterplan V2 („Objective & Constraints: weighted score, hard constraints, recommendation“), Fachkonzept V2 Abschnitt 4 („Optimierung als Objective unter Constraints“, „Recommended Candidate ist nicht zwingend der höchste Profit“), Zielarchitektur Abschnitt 7 („Der Objective Score muss transparent und zusammen mit Gewichtungen/Constraints gespeichert werden“) und die Bausteine `Objective`, `ObjectiveTerm`, `Constraint` aus WP02. Statt einer Kennzahl zum Sortieren gibt es jetzt ein gewichtetes Ziel aus mehreren Kennzahlen, harte Bedingungen und einen empfohlenen Kandidaten.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Score | Rang-Score: je Kennzahl der Perzentil-Rang im Lauf (0 = schlechtester, 1 = bester Kandidat), dann gewichteter Mittelwert. Score von 0 bis 1 |
| Fehlender Wert | Zählt in dieser Kennzahl als schlechtester Rang (0); im Ergebnis steht „–“ |
| Verletzte Bedingung | Der Kandidat steht hinter allen gültigen und ist markiert. Sind weniger als 5 gültig, füllen markierte die Top 5 auf |
| Empfehlung | Stabilität: unter den gültigen Top 5 der Kandidat mit dem besten Durchschnitts-Score aus ihm selbst und seinen getesteten Raster-Nachbarn. Ab WP12 entscheidet die Validation |

Abgeleitete Regeln, offen festgelegt:

- Gleichstand im Rang: Gleiche Werte teilen sich den Mittelwert ihrer Plätze. Ein Lauf mit einem Kandidaten gibt Rang 1.
- Der Score vergleicht Kandidaten innerhalb eines Laufs. Er wird beim Anzeigen aus den gespeicherten Kennzahlen berechnet, deshalb ändert er sich während ein Lauf noch rechnet.
- Eine Bedingung ohne Wert („ohne Wert“, zum Beispiel Profit-Faktor ohne Verlust-Trade) gilt als nicht erfüllt. So zählt sie nie still als erfüllt (Regel aus WP02).
- Ranking: gültige Kandidaten zuerst, je Teil nach Score, bei Gleichstand nach Kandidatennummer.
- Nachbar heißt: genau ein Parameter liegt einen Schritt daneben im Suchraster, bei Ja/Nein der andere Wert. Ein ungültiger Nachbar zählt mit Score 0. Ein Kandidat ohne getestete Nachbarn (häufig bei TPE) hat seinen eigenen Score als Stabilität. Bei Gleichstand gewinnt der höhere Rang.
- Keine gültigen Kandidaten unter den Top 5: keine Empfehlung, mit Hinweis.
- TPE lernt aus dem Score unter den Bedingungen. Gültige Kandidaten haben den Loss −Score (−1 bis 0), ungültige 2 − Score (1 bis 2). Da der Score vom ganzen Lauf abhängt, rechnet die Suche vor jedem Paket alle fertigen Kandidaten neu.
- Je Kennzahl höchstens ein Ziel-Eintrag; je Kennzahl höchstens eine Unter- und eine Obergrenze (Regeln aus WP02). Gewicht positiv.
- Anteile werden in der Oberfläche in Prozent eingegeben (Max. Drawdown höchstens 25 %) und exakt als Anteil gesendet (0.25). Das Backend speichert Anteile.
- Gespeichert werden Ziel und Bedingungen in der Konfiguration des Laufs; ein Schema-Wechsel ist nicht nötig. Läufe vor WP11 lesen sich als Ziel „1 × Kennzahl“ ohne Bedingungen. Die Rangfolge eines solchen Laufs bleibt gleich.

## Backend

| Teil | Datei | Inhalt |
|---|---|---|
| Domäne | `domain/research/scoring.py` | `percentile_ranks`, `score`, `ranked`, `loss`, `recommend`, `neighbours`; `Scored`, `Recommendation` |
| Suche | `application/search.py` | `TpeSearch` mit Ziel und Bedingungen; `metric_values` liest die gespeicherten Kennzahlen |
| Anwendungsfall | `application/optimizer.py` | `TermInput`, `ConstraintInput`; Prüfung (`_goal`), Speicherung, Lesen alter Läufe (`_stored_goal`); Ansicht mit Score, Status je Bedingung, Zahl gültiger Kandidaten und Empfehlung |
| API | `api/dto.py` | Anfrage: `objective` (Kennzahl, Richtung, Gewicht) und `constraints` (Kennzahl, `>=` oder `<=`, Grenze) statt `metric` und `direction`. Lauf: `objective`, `constraints`, `valid_candidates`, `recommendation` (Kandidat, Stabilität, Zahl der Nachbarn); je Kandidat `score`, `constraints`, `valid` |

## Frontend

| Teil | Datei | Inhalt |
|---|---|---|
| Typen | `services/optimizer.ts` | `ObjectiveTerm`, `GridConstraint`, `ConstraintStatus`, `Recommendation` |
| Modell | `features/builder/optimizerModel.ts` | Ziel- und Bedingungszeilen, `percentToFraction`, `objectiveText`, `constraintText`, `resultMetrics`, `newTerm`, `newConstraint` |
| Oberfläche | `features/builder/OptimizerPanel.tsx`, `builder.css` | Abschnitt „Ziel und Bedingungen“ mit Tabellen zum Hinzufügen und Entfernen und einer Erklärung des Scores. Ergebnis mit Score, Status der Bedingungen, markierter Empfehlung und ausgegrauten ungültigen Kandidaten |

## Später

- Validation als Grundlage der Empfehlung (WP12).
- Heatmaps und Projektionen des Scores (WP13).

## Tests

- Backend 316 (`uv run pytest -q`), davon neu `tests/unit/test_scoring.py` (6) und 3 API-Tests in `tests/integration/test_optimizer_api.py`: Ziel und Bedingung ranken und empfehlen, keine gültigen Kandidaten ergeben keine Empfehlung, falsche Ziele und Bedingungen werden abgelehnt. Der Neustart-Test prüft zusätzlich das Lesen eines Laufs vor WP11.
- Frontend 40 (`npm test -- --run`), davon 2 neue Modell-Tests; `npm run build` ohne Fehler.
- V1 unverändert: Golden-Tests grün.
