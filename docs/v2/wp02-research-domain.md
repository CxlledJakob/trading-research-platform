# V2 · WP02 Research Domain

Stand: 20.10.2026. Paket `backend/app/domain/research/`. Die Typen beschreiben Research. Sie führen nichts aus und speichern nichts.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Was heißt „Asset/Universe“ in einem Experiment? | Ein Experiment hat genau ein Asset. Mehrere Assets sind mehrere Experimente |
| Welche Parameter-Typen gibt es? | Integer und Decimal mit Minimum, Maximum und Schritt; Auswahl aus fester Liste. Boolean ist die Auswahl `(False, True)` |

## Typen

| Typ | Datei | Regeln |
|---|---|---|
| `Parameter`, `ParameterSpace`, `ParameterSet` | `parameters.py` | Beide Grenzen liegen auf dem Schrittgitter, der Standardwert ebenfalls. Ein Parameter mit `optimizer_enabled=False` behält seinen Standardwert. Kandidaten kommen in fester Reihenfolge, der erste Parameter ändert sich am langsamsten. `is_within` prüft, ob ein eingeengter Suchraum im Raum der Strategieversion liegt |
| `Metric`, `ObjectiveTerm`, `Objective` | `objective.py` | Jede Kennzahl hat eine ausdrückliche Richtung und ein positives Gewicht und kommt einmal vor. Die Verrechnung zu einem Score folgt in WP11 |
| `Constraint`, `check_constraints` | `objective.py` | Harte Grenze `>=` oder `<=`. Ein fehlender Wert ergibt `undefined`, nie `satisfied`. Je Kennzahl höchstens eine untere und eine obere Grenze |
| `Benchmark` | `benchmark.py` | Buy & Hold des eigenen Assets oder ein anderes gespeichertes Asset |
| `StrategyVersion`, `StrategyRef` | `strategy_version.py` | Unveränderlich, Versionen ab 1. Python-Versionen nennen eine registrierte Strategie. Builder-Versionen tragen die IR als Text; die IR selbst kommt mit WP06 |
| `Experiment`, `DataContext`, `OptimizerConfig` | `experiment.py` | Ein Asset, eine Quelle, ein Adjustment-Status, Daily-Signal und 4H oder keine Intrabar-Auflösung. Ausführungspolitik `next_open_stop_price_v1`, Split `chronological_60_20_20` fest. Ziel und Bedingungen nur mit Optimizer; ein Optimizer braucht mindestens zwei Kandidaten. TPE braucht ein Kandidatenbudget. Kosten- und Sizing-Währung gleich der Asset-Währung |
| `StrategyId`, `ExperimentId` | `app/domain/ids.py` | gleiches Format wie `AssetId` |

Feste Werte: `TRAIN_FRACTION = 0.6`, `VALIDATION_FRACTION = 0.2`, `TEST_FRACTION = 0.2`, `TOP_CANDIDATES = 5`.

## Bewusst später

- Speicherung von Strategieversionen in WP08 und von Experimenten in WP17.
- Score aus gewichteten Kennzahlen und die Regel für `undefined` im Ranking in WP11.
- Berechnung der Kennzahlen (CAGR, Sharpe und weitere) in WP05.
- Aufteilung der Daten in WP12.
- Ober- und Untergrenze für die Größe eines Suchraums in WP09.

## Tests

`backend/tests/unit/test_research_domain.py`, 28 Tests. Die gesamte Backend-Suite: 212 passed. V1-Code ist bis auf zwei neue ID-Typen in `ids.py` unverändert.
