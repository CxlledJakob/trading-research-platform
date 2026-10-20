# V2 · WP06 Strategy IR und Condition Engine

Stand: 20.10.2026. Paket `backend/app/domain/strategy/ir/`. Grundlage: Fachkonzept V2 Abschnitt 3 und Technisches Gesamtkonzept V2 Abschnitt 6 (Conditions Price, Volume, Indicator, Cross, Boolean; Vergleiche `> < >= <= == !=` und Cross Above/Below; AND, OR, NOT; IF/ELSE; Aktionen BUY, SELL, CLOSE, SL, TP; Parameter; keine freien Schleifen). Die IR ist der verschachtelte Logikbaum hinter dem Builder (WP07). Python-Strategien bleiben unverändert.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Warmup | Dreiwertige Logik. Ein Wert ohne Grundlage ist unbekannt; NOT behält unbekannt; AND/OR nach Kleene; ein IF mit unbekannter Bedingung führt keinen Zweig aus |
| Mehrere Aktionen am selben Close | Je Art gilt die erste in Baumreihenfolge. CLOSE schlägt SELL, ein Ausstieg schlägt BUY. SL und TP kombinieren mit allem |
| SELL-Menge | Anteil der Position (0 < Anteil ≤ 1) oder Stückzahl, beides auch als Parameter |
| SL und TP | Preis-Ausdrücke mit `+ − × ÷` über Preise, Volumen, Indikatoren, Parameter und Konstanten. SL zusätzlich mit optionalem Trail-Abstand |
| Indikatoren | SMA, EMA, RSI, MACD-Linie, -Signal, -Histogramm mit frei wählbaren Perioden |

Abgeleitete Regeln, offen festgelegt:

- Ist ein verlangter SL- oder TP-Wert unbekannt oder nicht positiv, gilt diese Aktion nicht. Ein BUY am selben Close entfällt dann ebenfalls, damit kein Einstieg ohne den angeforderten Schutz entsteht.
- CLOSE und SELL zählen nur bei offener Position, sonst blockieren sie kein BUY.
- SET_STOP ohne Preis behält den aktuellen Stop; der Trail ist der angegebene, ohne Angabe keiner. SET_TARGET setzt das Ziel für die ganze Position.
- Ein Anteil von 1 verkauft alles; ein Anteil außerhalb von (0, 1] oder Stückzahl ≤ 0 feuert nicht. Mehr Stück als gehalten lehnt die Engine wie in V1 ab.
- BUY nutzt den Lauf-Sizer aus WP04 (`Decision.buy`). Ein BUY bei offener Position stockt auf; wer das nicht will, prüft `in_position`.

## Bausteine

| Teil | Datei | Inhalt |
|---|---|---|
| Knoten | `nodes.py` | Werte `Const`, `Param`, `Price` (open/high/low/close), `Volume`, `Indicator`, `Arith`; Bedingungen `Compare`, `Cross`, `And`, `Or`, `Not`, `Flag`, `InPosition`, `Param`; Anweisungen `If`, `Buy`, `Sell`, `Close`, `SetStop`, `SetTarget`; `Program` mit `IR_VERSION = 1`. `offset` blickt Bars zurück, nie nach vorn |
| Kanonischer Text | `codec.py` | `dumps`/`loads`: JSON mit sortierten Schlüsseln, ohne Leerraum, Zahlen als Dezimaltext. Ein Programm hat genau einen Text; das ist `StrategyVersion.source` für Builder-Versionen. Lesen ist streng: unbekannte Typen und fehlende oder zusätzliche Felder sind Fehler |
| Validierung | `validation.py` | `problems()` liefert alle Probleme mit Pfad, z. B. `body[1].condition.left`. Geprüft: Parameter existiert und passt zum Platz (Zahl, ganzzahlige Periode ≥ 1, boolesche Auswahl als Bedingung), jeder Parameter wird genutzt, MACD fast < slow für alle erlaubten Werte, SELL-Anteil in (0, 1], Stückzahl und Trail positiv, keine Division durch die Konstante 0, das Programm enthält ein BUY |
| Laufzeit | `runtime.py` | `IrStrategy(program, space, parameters)` validiert, bindet die Parameter und erfüllt das Strategy-Protokoll. Indikatoren rechnen je Close einen Schritt weiter; ein Test belegt Gleichheit mit `sma`, `rsi`, `macd` aus V1. `version` ist ein Hash aus Programmtext und Parametern |

Cross Above heißt: am vorigen Close links ≤ rechts und jetzt links > rechts; Cross Below spiegelbildlich. 2500 Daily-Bars laufen in rund 0,1 s.

## Bewusst später

- Oberfläche des Builders in WP07; Speicherung von Versionen in WP08.
- Weitere Indikatoren (z. B. ATR, Bollinger) bei fachlichem Bedarf.
- Teil-Ziel (Target mit Menge) ist in der Engine vorhanden, in der IR nicht.

## Tests

`backend/tests/unit/test_strategy_ir.py`, 16 Tests, darunter: IR-Cross ergibt Fill für Fill dieselben Fills wie V1-`SmaCross`, auch mit anderem Parameter. Die gesamte Backend-Suite: 260 passed.
