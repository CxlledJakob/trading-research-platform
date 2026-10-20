# V1-Stand nach WP20

Stand: 18.10.2026. Dieses Dokument ist die Grundlage, um V1 zu bewerten und danach V2 zu planen. Die Abschnitte 2 bis 17 beschreiben, was gebaut ist, wie es fachlich und technisch funktioniert, welche Entscheidungen gefallen sind und was schwach ist. Abschnitt 18 ist die Prüfliste für die eigene Bewertung. Abschnitt 19 sammelt den Stoff für eine V2-Planung und legt noch keine Reihenfolge fest.

Die verbindliche Grundlage bleiben die fünf V1-Dokumente unter `docs/source/` vom 12.10.2026, heute mit der Endung `_v1_0.md` beziehungsweise `_v1.md`. Dieses Dokument ersetzt sie nicht. Es ist der Abschlussbericht, den der Projektplan als Teil des Handoffs nennt und den WP20 als „Dokumentation“ verlangt, ohne Form oder Umfang festzulegen. Das Git-Tag `v1.0.0` auf `f4c7763` wurde am 20.10.2026 mit WP00 der V2 gesetzt.

## 1. Was die Quelldokumente zum Schluss verlangen

Der Projektplan endet bei WP20: Setup, Dokumentation, Smoke Tests, Freeze. Der Release-Freeze sagt nur: V1 wird freigegeben, wenn Kernfunktionen, Tests, lokale Reproduzierbarkeit und Datenabdeckung nachweisbar sind. Danach ist kein weiteres Work Package definiert. Es gibt auch keine Vorgabe, ein Handbuch, eine Architekturzeichnung oder einen Betriebskommentar zu schreiben.

Erfüllt ist der reproduzierbare Start über README, `uv.lock` und die Qualitätsbefehle. Erfüllt sind die Tests der Kernfunktionen. Nachweisbar, aber unvollständig, ist die Datenabdeckung: der Abruf vom 18.10.2026 ist gelaufen und hat Lücken gelassen. Die sind unten aufgeführt. Eine Freigabe im Sinn „jedes Starter-Asset hat Daily und 4 Stunden über viele Jahre“ wäre falsch.

## 2. Fachlicher Umfang von V1

Die Plattform ist lokal, für eine Person, unter Windows gedacht. Es gibt keinen Broker, kein Live-Trading und keine Live-Daten. Die Pipeline ist:

Marktdaten, Indikatoren, Bedingungen, Signale, Strategie, Order-Intent, Ausführung, Konto, Ergebnis.

Signal, Auftrag und Fill bleiben getrennte Dinge. Eine Bedingung erzeugt ein Signal. Eine Strategie entscheidet. Die Ausführung füllt. Das Konto bucht.

Gebaut sind:

- Daily und 4 Stunden, soweit ein Provider sie liefern kann. 1 Stunde ist V2.
- Ein Asset je Backtest. Startkapital 10000 in der Währung des Wertpapiers. Das Fachkonzept schreibt „10.000 €“. Umgesetzt ist 10000 in der Instrumentwährung, weil ein Backtest nicht umgerechnet wird.
- Python-Strategien mit Kauf, Verkauf, Stop, Ziel, Trailing, Teilausstieg, erneutem Einstieg und Pyramiding über mehrere Lots. Kein Leerverkauf, keine Limit-Einstiege, keine Stop-Einstiege.
- Vier Größen: feste Stückzahl, fester Betrag, Kontoprozent, Risikoprozent. Compounding ist an und abschaltbar.
- Kosten: Fix, Prozent, Minimum, Freigrenze, Maximum, Spread, Slippage. Steuern und Börsenplatzgebühren fehlen, das ist V2.
- SMA 50/100/200, RSI 14, MACD 12/26/9.
- Kennzahlen, Equity, Drawdown, Journal, drei CSV-Dateien.
- Acht Seiten: Dashboard, Watchlist, Chart, Backtesting, Portfolio, Paper Trading, Alerts, Einstellungen.
- Zwei getrennte manuelle Euro-Konten. Automatisiertes Paper Trading ist V2.

## 3. Aufbau

```text
backend/app/api              HTTP, DTOs, ein Request zur Zeit
backend/app/application      Use Cases: Research, Datenupdate, Konten, Alerts, Übersicht
backend/app/domain           Fachlogik ohne Provider und ohne SQLite
backend/app/infrastructure  Provider, SQLite, Parquet, Logs
backend/tests                unit, integration, regression
frontend/src                 React, TypeScript, Vite
scripts                      POC, Seed, Datenupdate, Lint, Tests
docs/source                  Spezifikation 2.0
docs/wp1                     Capability-Matrix vom 14.10.2026
data                         lokal, nicht versioniert
```

Die Schichten sind Ordner. Analyse, Strategie, Backtest, Daten und Persistenz sind Zuständigkeiten in diesen Ordnern, keine eigenen Top-Level-Pakete.

Das Frontend rechnet keine Indikatoren, keine Kosten und keine Gewinne. Es zeigt, was die API als Text und Zahlen liefert, und formatiert sie. Provider-Namen und Abrufdetails stehen nicht in der Domain und nicht im Backtest. Eine Serie hat eine Quelle und einen Adjustment-Status. Ein stiller Wechsel des Providers ist abgelehnt.

SQLite hält Stammdaten, Mappings, Update-Protokolle, Backtest-Läufe, manuelle Konten, Wechselkurse und Alerts. Schema-Version ist 5. Parquet hält OHLCV, eine Datei je Asset, Zeitrahmen und Adjustment: `data/market/{asset_id}/{timeframe}/{adjustment}.parquet`. Preise liegen dort als exakter Dezimaltext. Die Parquet-Schema-Marke ist `1`.

Intern ist die Zeit UTC. Ein Daily-Bar bleibt auf dem Datum seiner gespeicherten UTC-Marke. Die Oberfläche verschiebt Tageskerzen nicht auf 09:30. 4-Stunden-Bars nutzen die Unix-Sekunde und eine UTC-Anzeige.

## 4. Daten, Provider und der echte Abruf

### 4.1 Was WP1 gezeigt hat

Die Matrix unter `docs/wp1/` ist der Nachweis, keine Laufzeitlogik. Stand der Klassifikation ist der 14.10.2026. Yahoo liefert Daily und hat kein natives 4-Stunden-Intervall. Es wird nichts aus Daily oder 1 Stunde zu 4 Stunden zusammengesetzt. Alpaca und Twelve Data haben 4 Stunden für einen Teil der Liste. CoinGecko liefert keine V1-Bars und wird nicht angebunden. Index-ETFs wie SPY oder QQQ sind in der Matrix nur Kandidaten. Sie werden nicht als Mapping des Index gespeichert.

Yahoo mit `auto_adjust=False` liefert bereits split-bereinigtes OHLC. Adj Close wird ignoriert, damit Dividenden im Kurs bleiben. Twelve Data nutzt `adjust=splits`. Alpaca-Aktien nutzen `adjustment=split` auf dem IEX-Feed. Crypto bleibt `raw`. Aktien, ETFs und Indizes bleiben `split`. Ein Backtest lehnt eine Serie ab, deren Adjustment nicht zum Asset-Typ passt.

### 4.2 Starterliste

`python -m scripts.seed_starter` liest `scripts/provider_poc/assets.py` und `docs/wp1/capability_matrix.csv` und schreibt nach `data/`. Am 18.10.2026 waren das 78 neue Assets und 143 Mappings. Ein zweiter Lauf legt nichts doppelt an und behält eine vorhandene `asset_id`.

Regeln der Auswahl, je Symbol und Zeitrahmen:

- nur yfinance, alpaca, twelvedata
- nur AVAILABLE, danach PARTIAL
- bei gleichem Rang die Reihenfolge yfinance, alpaca, twelvedata
- UNAVAILABLE, leeres Provider-Symbol und CoinGecko fallen weg
- Priorität 1, eine Serie, eine Quelle

Der Name eines Starter-Assets ist sein Symbol. Die WP1-Liste enthält keine Firmennamen, und es wurden keine erfunden. `asset_id` ist `asset-{symbol in Kleinbuchstaben}`. Aktiv ist wahr. Land nur bei US, DE, HK, JP. Deutsche Aktien bekommen die Börse XETRA.

Währungen, festgelegt im Seed und nicht aus einem Kursfeed:

- US-Aktien, US-ETFs und Crypto: USD
- deutsche Aktien: EUR
- SPX, DJI, NDX, RUT: USD
- DAX, CAC40, STOXX50: EUR
- FTSE100: GBP
- HSI: HKD
- NIKKEI225: JPY

Die inaktive Serie DEMO ist kein Starter-Asset. Sie kommt aus `python -m scripts.seed_demo_chart`: 260 synthetische Daily-Bars bis zum 16.10.2026 und 80 Vier-Stunden-Bars. Sie ist kein Marktpreis. Ein Datenupdate überspringt sie, weil `active` falsch ist.

### 4.3 Abruf vom 18.10.2026

`python -m scripts.run_data_update` lief gegen die lokale Datenbank. Ergebnis: 138 Serien aktualisiert, 2 übersprungen, 18 fehlgeschlagen. Das Skript endet mit Code 1, sobald etwas fehlschlägt. Die zwei übersprungenen Serien sind Daily und 4 Stunden von DEMO.

Fehlgeschlagen, weil kein 4-Stunden-Mapping existiert:

BAYN, CAC40, DJI, EVD, FTSE100, HSI, NDX, NIKKEI225, RENK, RUT, SIE, SPX, STOXX50.

Fehlgeschlagen, weil Twelve Data das Symbol mit HTTP 404 ablehnt:

ADA, BNB, XRP, jeweils 4 Stunden.

Fehlgeschlagen, weil der gespeicherte Daily-Bar die eigene Prüfung nicht besteht (`high` deckt `open` und `close` nicht ab):

BAYN und CBK, Daily.

Damit haben diese beiden Namen auch keinen Tageskurs in der Watchlist. Die übrigen Daily-Serien der Starterliste sind angekommen. 4 Stunden fehlen genau dort, wo die Matrix keinen brauchbaren Alpaca- oder Twelve-Data-Nachweis hatte, plus die drei Crypto-Symbole, deren Mapping der Anbieter selbst ablehnt. Das ist der Stand der Abdeckung. Es ist kein Beleg für fünf oder zehn Jahre auf jeder Serie und kein Beleg für 4 Stunden auf jedem Namen.

Einstellungen zeigten danach: Yahoo 78 Mappings, Alpaca 62, Twelve Data 3. Ob ein Schlüssel gesetzt ist, wird als Ja oder Nein gemeldet. Der Schlüsselwert geht nicht an die Oberfläche und nicht ins Log.

Ein Datenupdate über den Knopf `POST /data-update` macht dasselbe wie das Skript und hält dabei die eine API-Sperre für die ganze Dauer. Zwei Schreiber auf dieselbe SQLite-Datei, Skript und Knopf zugleich, sind zu vermeiden.

## 5. Indikatoren

`analyze` rechnet auf einer Bar-Serie SMA 50, 100 und 200, RSI 14 nach Wilder und MACD 12/26/9. Jeder Wert benutzt nur den aktuellen Bar und ältere Bars. Solange die Periode nicht voll ist, bleibt der Wert leer. Die EMA startet mit dem einfachen Mittel der ersten Periode.

Der Trend ist aufwärts, wenn SMA 50 über SMA 200 liegt, abwärts wenn darunter, seitwärts wenn beide gleich sind. Ob der Schluss über, unter oder auf SMA 200 liegt, ist ein eigenes Merkmal mit 1, −1 oder 0.

Die Watchlist braucht nur den letzten Punkt. Dafür gibt es `last_indicators`. SMA 200 ist die Summe der letzten 200 Schlüsse. RSI und MACD laufen über die ganze Schlussreihe, speichern aber keine Punktliste. Ein Test auf 260 wechselnden Schlüssen prüft, dass dieser letzte Punkt mit `analyze` übereinstimmt. Chart und Backtest benutzen weiter die volle Reihe, weil sie gezeichnet wird.

Die Perioden 50/100/200, 14 und 12/26/9 sind die V1-Standardwerte der Oberfläche. In einer Python-Strategie ist die Periode ein Argument. Eine Oberfläche zum Einstellen beliebiger Perioden ist V2.

## 6. Backtest

`EXECUTION_POLICY` ist `next_open_stop_price_v1`.

Der Lauf geht die Daily-Serie chronologisch durch. Die Strategie sieht nur Bars bis zum aktuellen Schluss, das Konto und den aktiven Schutz. Sie entscheidet am Daily-Schluss. 4 Stunden erzeugen keine Signale. Eine Entscheidung wird zum nächsten vorhandenen Daily-Open gefüllt, nicht im selben Bar. Eine Entscheidung am letzten Schluss wird verworfen, weil kein nächstes Open existiert. Die Strategie wird an diesem Schluss trotzdem aufgerufen.

Stop und Ziel werden danach innerhalb des Tages geprüft. Gibt es 4-Stunden-Bars dieses Tages, entscheiden die. Fehlen sie, entscheiden Daily-Hoch und Daily-Tief, und der Lauf merkt sich `daily_fallback`. Der Lauf speichert insgesamt `4h`, `daily`, `mixed` oder `none`.

Liegen Stop und Ziel im selben Bar, gewinnt der Stop, der zu Beginn des Bars aktiv war (`stop_at_open`). Über verschiedene 4-Stunden-Bars gewinnt das frühere Ereignis. Das Fachkonzept sagt an dieser Stelle „konservativ das schlechtere Ereignis zuerst“. Umgesetzt ist die Regel „der zu Bar-Beginn aktive Stop“, nicht ein nachträglicher Vergleich, welches Ergebnis dem Konto mehr schadet.

Ein Trailing-Stop wird erst nach dem Daily-Bar aus dem Daily-Hoch nachgezogen. Der erste Trail einer neuen flachen Position ist das Maximum aus explizitem Stop und `Open minus Trail`. Ein Gap durch den Stop füllt zum Stop-Preis, nicht zum Open jenseits des Stops. Eine offene Position am letzten Tag wird zum Schluss dieses Tages geschlossen und als `OrderRole.END` markiert.

Spread und Slippage liegen als Anteil auf dem Fill-Preis, vollständig und zu Ungunsten des Traders. Die Gebühr ist `max(Minimum, Fix + Prozent × Orderwert)`, optional durch ein Maximum gedeckelt. Ab der Freigrenze ist sie 0. Eine Freigrenze von 0 schaltet das aus. Die Gebühr bleibt im Cash und verändert den Lot-Preis nicht.

Profile: `zero`. `trade_republic` ist 1,00 fix, Spread und Slippage je 0,05 Prozent. `ing` ist 4,90 plus 0,25 Prozent, Minimum 4,90, Maximum 69,90, derselbe Spread und dieselbe Slippage. Beträge sind in der Währung des Assets.

Das Konto des Backtests ist ein FIFO-Konto in einer Währung. Ein Verkauf schließt das älteste Lot. Der realisierte Gewinn ist Verkaufspreis minus Lot-Preis. Risikoprozent ohne Stop wird abgelehnt. Passt die Position nicht ins Cash, wird sie abgelehnt und nicht verkleinert. Mit Compounding ist die Basis die aktuelle Equity, ohne Compounding das Startkapital.

Beispiele, keine Empfehlungen: `SmaCross` kauft, wenn der Schluss die SMA von unten kreuzt, und verkauft beim Kreuz von oben. Eine bestehende Position wird nicht aufgestockt. `ProtectedEntry` kauft einmal und setzt Stop, optionales Ziel und optionalen Trail. Eine Zielmenge verkauft nur diesen Teil.

Ein Lauf speichert Lauf-ID, Asset, Zeitraum, Zeitrahmen, Strategieversion, Kostenprofil, Sizing, Execution Policy, Provider und Adjustment. Die drei CSVs liegen unter `data/exports/`. Dieselben Daten liegen in SQLite.

Der feste Regressionstest hält einen synthetischen SMA-Kreuz-Lauf fest. 80 Daily-Bars, Periode 5, eine Einheit, kein Compounding, keine Kosten: 1 Trade, Nettogewinn −40, Endkapital 9960, nicht am Ende geschlossen. 1260 Daily-Bars, Periode 50: 20 Trades, Nettogewinn −800, Endkapital 9200, unter fünf Sekunden. Diese Zahlen sind die Semantik. Eine Änderung daran ist eine Änderung der Ausführung und muss erklärt werden.

## 7. Manuelle Konten und Euro

Portfolio und Paper Trading sind zwei Konten. Sie beeinflussen einander nicht und beeinflussen den Backtest nicht. Jedes startet mit 10000 Euro.

Lots speichern Menge und Preis in der Währung des Assets. Ein Kauf gibt Euro-Cash aus: Nominal mal `eur_per_unit` plus Gebühr. Ein Verkauf nimmt Euro-Cash ein: Nominal mal Kurs minus Gebühr. Der realisierte Euro-Gewinn eines Verkaufs ist `(Ausstieg minus Lot-Preis) mal geschlossene Menge mal aktueller Kurs`. Die Gebühr mindert das Cash und geht nicht in den Lot-Preis. FIFO. Zu wenig Cash und ein Verkauf über den Bestand werden abgelehnt. Die Gebühr ist optional, Standard 0, in Euro.

Es gibt eine Tabelle `fx_rates`. Euro ist immer 1 und kann nicht geändert werden. Andere Währungen haben keinen erfundenen Marktkurs. Ein Trade oder eine Bewertung in einer anderen Währung wird abgelehnt, bis ein Kurs gespeichert ist. Der Kurs hat kein Datum und kommt von keinem Anbieter. Eine Änderung bewertet offene Positionen neu und schreibt vergangene Cash-Bewegungen nicht um.

Der Marktkurs einer offenen Position ist der letzte gespeicherte Daily-Schluss, wenn er da ist. Fehlt der Kurs oder der Euro-Kurs, bleibt der Euro-Marktwert unbekannt. Die Summe ist Cash plus bewertete Positionen nur dann, wenn jede offene Position bewertet und umgerechnet werden kann.

`Money` rechnet nicht selbst um und lehnt gemischte Währungen ab. Die Umrechnung passiert, bevor das manuelle Cash sich ändert. Der Backtest bleibt unberührt.

CORS erlaubt nur GET und POST. Kurse werden deshalb mit `POST /fx-rates` gespeichert, nicht mit PUT.

## 8. Alerts

Eine Regel gilt für ein gespeichertes Asset und nur für den letzten Daily-Bar. Bedingungen nutzen die vorhandenen Operatoren und die Felder Schluss, SMA 50/100/200, RSI 14, MACD-Linie, Signallinie und Histogramm. Die rechte Seite ist eine Zahl oder ein anderes dieser Felder. Mehrere Bedingungen gelten mit UND oder ODER. UND braucht alle, ODER braucht eine. Ein leerer Warmup-Wert trifft nicht zu. Eine abgeschaltete Regel wird übersprungen.

Das Fachkonzept nennt auch Signalbedingungen. Umgesetzt sind Preis und Indikator. Strategie-Signale lösen keine Alerts aus. Das war eine ausdrückliche Entscheidung.

Die Prüfung ist `POST /alerts/evaluate`, ausgelöst durch den Knopf. Ein bloßes Laden der Seite prüft nicht. Je Regel und Bar-Zeitstempel gibt es höchstens ein Ereignis. Dieselbe Kerze noch einmal zu prüfen legt kein zweites an. Es gibt keine E-Mail und keinen Live-Push.

## 9. Oberfläche

Navigation, auf Deutsch, in dieser Reihenfolge: Dashboard, Watchlist, Chart, Backtesting, Portfolio, Paper Trading, Alerts, Einstellungen.

Dashboard: Anzahl der Assets, Euro-Cash beider Konten, relevante Assets, die letzten acht Backtests, die letzten acht Alert-Ereignisse. Relevant heißt: das Asset hat ein offenes manuelles Lot, einen gespeicherten Backtest oder ein Alert-Ereignis. Die Liste ist nach Symbol sortiert und auf acht Einträge begrenzt. Das ist die Auslegung von „relevante Assets“ aus dem Fachkonzept, keine zweite Watchlist.

Watchlist: alle gespeicherten Assets, auch die inaktive DEMO, nach Symbol. Kurs ist der letzte Daily-Schluss. Die Tagesänderung ist Differenz und Prozentsatz gegen den vorherigen Schluss, mit Währungskürzel. SMA 50/100/200, Lage zur SMA 200, Trend als Pfeil, RSI als kleine Skala, MACD-Linie. Die MACD-Farbe folgt dem Vorzeichen des Histogramms. Leere Zellen bleiben leer, die Zeile bleibt. Spaltenköpfe sortieren im Browser. Das Symbol öffnet `/chart?asset=`. Eine Kartenansicht wurde ausprobiert und verworfen. Spaltenauswahl und eigene Indikatoren je Wertpapier sind später und nicht gebaut.

Chart: Kerzen, SMA auf dem Kurs, RSI und MACD darunter, Daily und 4 Stunden, Zoom und Verschieben. Trades, Einstieg, Ausstieg, Stop und Ziel stehen nicht auf dieser Seite. Das Fachkonzept listet sie beim Chart. Die Entscheidung war, sie auf der Backtest-Seite zu zeigen, gewählt aus der Laufhistorie. Der Fill-Preis bleibt das Open des nächsten Bars.

Backtesting: eine Seite. Asset, registrierte Strategie, vier Größen, Compounding standardmäßig an, Kostenprofil oder eigene Kosten, optional ein inklusiver UTC-Zeitraum. Das Startkapital wird nicht vom Formular geschickt. Die Historie lädt `GET /backtests/{id}`. Ergebnis: Kennzahlen, Equity-Linie, Daily-Chart mit Kauf- und Verkaufsmarken und gestrichelten Stop- und Zielpreisen. Ein Trail ist ein gespeicherter Abstand, keine waagerechte Linie. Dazu Journal und drei CSV-Downloads.

Portfolio und Paper Trading teilen sich eine Buchungsmaske. Asset, Kauf oder Verkauf, Menge, Preis vorbelegt mit dem letzten Daily-Schluss, optionale Euro-Gebühr, Kurseditor.

Alerts: Regel anlegen, aktivieren, prüfen. Die lokale Prüfung vom 18.10.2026 hat auf DEMO die Regel „Kurs über 100“ angelegt und ein Ereignis für den 16.10.2026 geschrieben. Ein zweites Prüfen legt dasselbe Ereignis nicht noch einmal an. Der Integrationstest deckt das ab.

Einstellungen: Provider-Name, ob ein Schlüssel da ist, Anzahl der Mappings, Zähler und Fehler des letzten Updates, Euro-Kostenprofile. Der Knopf „Daten aktualisieren“ ist der lange POST.

Die API läuft auf `http://127.0.0.1:8000`, die Oberfläche auf `http://127.0.0.1:5173`. `TRP_DATA_DIR` und `VITE_API_BASE` ändern die Pfade. Beim Start liest die API die `.env` im Repository, ohne gesetzte Variablen zu überschreiben, und schreibt die Schlüssel nicht ins Log.

## 10. API, Fehler und die eine Sperre

Beträge sind Dezimalstrings. Es gibt keinen Login. CORS erlaubt GET und POST von `127.0.0.1:5173` und `localhost:5173`.

Die Routen sind Health, Watchlist, Assets, Bars, Analyse, Strategien, Kostenprofile, Backtests inklusive CSV, Wechselkurse, die beiden Konten, Alerts, Dashboard, Einstellungen und Datenupdate. Die OpenAPI-Seite ist `/docs`.

Ein unbekannter Pfad antwortet 404, eine fachlich ungültige Anfrage 422. `detail` ist ein Text. Ein Validierungsfehler wird zu `Ort: Meldung`, mehrere durch Semikolon verbunden. Eine unerwartete Exception wird 500 mit dem Text „Interner Fehler.“ Der Exception-Text bleibt im Log und geht nicht an den Client. Logs sind UTC.

Eine Middleware lässt immer nur einen HTTP-Request auf die gemeinsame SQLite-Verbindung. Das ist ein asyncio-Lock, kein Thread-Lock in der Middleware. Ein Thread-Lock hat den echten Server blockiert. Die Verbindung selbst erlaubt `check_same_thread=False`.

Diese Sperre ist der Grund, warum eine langsame Seite alle anderen Seiten mit blockiert. Sie ist für einen lokalen Nutzer richtig, solange kein Request minutenlang rechnet.

## 11. Watchlist-Leistung

Nach dem echten Abruf lagen etwa 600.000 Daily-Schlüsse in 77 Dateien. Die erste Watchlist hat jede Datei vollständig in Bar-Objekte gelesen und für jeden Bar die komplette Indikatorreihe gebaut. Ein Aufruf dauerte etwa eine Minute. In der Zeit stand die Seite auf „Watchlist wird geladen“, und Dashboard, Chart und Einstellungen kamen nicht an die API.

Der jetzige Weg liest für die Watchlist die Schluss-Spalte und den letzten Zeitstempel, rechnet nur den letzten Indikatorstand und schreibt das Ergebnis nach `data/market/watchlist_cache.json`. Der Eintrag gilt, solange Größe und Änderungszeit der Parquet-Datei gleich bleiben. Der erste Lauf über die volle Liste dauerte hier etwa 3,6 Sekunden. Jeder weitere etwa 0,02 Sekunden. Im Browser kam die Tabelle danach in etwa 50 Millisekunden, auch nach einem Wechsel auf den AAPL-Chart und zurück.

Ein einzelner Chart bleibt teurer, weil er die ganze Reihe zeichnet. AAPL brauchte beim Prüfen etwa 1,2 Sekunden für die Bars und etwa 2,7 Sekunden für die Analyse. Während dieser eine Request läuft, warten die anderen Seiten. Das ist Sekunden, nicht eine Minute, und es betrifft ein Asset, nicht den ganzen Katalog.

Die Cache-Datei unter `data/market/` wird nicht versioniert. Eine ältere Datei `data/watchlist_cache.json` im Datenwurzelverzeichnis ist ein Überbleibsel des ersten Versuchspfads und wird nicht gelesen.

## 12. Tests und Start

Backend, im Verzeichnis `backend`, mit `uv` auf dem Pfad:

```text
uv run ruff format app tests ..\scripts
uv run ruff check app tests ..\scripts
uv run pytest -q
```

Der letzte vollständige Lauf am 18.10.2026 hatte 161 bestandene Tests. Frontend: 21 Tests und ein Produktionsbuild. Ruff prüft `app`, `tests` und `../scripts`, Zeilenlänge 88.

Aus dem Repository-Root gehen auch `python -m scripts.lint`, `python -m scripts.run_tests` und `python -m scripts.check`. Dafür muss `uv` aufrufbar sein. Unter Windows liegt es oft in `%USERPROFILE%\.local\bin` und nicht auf dem normalen Pfad.

Start der API im Verzeichnis `backend`:

```text
uv run uvicorn app.api.app:create_default_app --factory --host 127.0.0.1 --port 8000
```

Start der Oberfläche im Verzeichnis `frontend`: `npm install`, dann `npm run dev`.

Python ist 3.12, festgehalten in `uv.lock`. Frontend ist Vite. Node beim letzten Build war v24.

## 13. Entscheidungen, die von einer wörtlichen Lesart abweichen

Diese Punkte sind festgelegt und sollen nicht still zurückgedreht werden.

- Trades, Stop und Ziel liegen auf der Backtest-Seite, nicht auf der Chart-Seite.
- Die Zeitachse zeigt die gespeicherte UTC-Zeit. Tageskerzen werden nicht auf die Eröffnung verschoben.
- Der Backtest rechnet nicht in Euro um. Nur die manuellen Konten tun das, mit einem undatierten Kurs.
- Alerts sind Preis und Indikator mit UND oder ODER. Keine Strategie-Signale, keine E-Mail.
- Die Watchlist ist der ganze gespeicherte Katalog, keine selbst gepflegte Liste.
- DEMO ist eine lokale synthetische Serie und nicht Teil der Starterliste.
- Index-ETF-Kandidaten werden nicht als Mapping gespeichert.
- Yahoo-4-Stunden werden nicht durch Resampling erzeugt.
- CoinGecko wird nicht angebunden.
- Es gibt kein Git-Tag für V1.
- Asset-Namen der Starterliste sind die Symbole.

## 14. Was beim Bau problematisch war

Die leere Asset-Liste nach den ersten Seiten war richtig: vor WP20 war die Starterliste bewusst nicht eingespielt. DEMO wurde nur angelegt, damit der Chart sichtbar wurde.

Die Watchlist-Gestaltung ist zweimal verworfen worden. Zuerst eine Texttabelle, dann Karten. Geblieben ist eine dichte Tabelle mit RSI-Markierung und Trendpfeil. Sie ist als Prototyp akzeptiert, nicht als fertige Spaltenkonfiguration.

Ein Default `markers = []` an der Chart-Komponente hat den Chart bei jedem Render neu aufgebaut. Die leeren Listen sind deshalb Modulkonstanten.

Das manuelle Cash zeigte zeitweise `9900.0`, weil eine Dezimalmultiplikation die Schreibweise nicht normalisiert. Normalisiert werden Euro-Cash, realisierte Gewinne und Bewertungen. Nicht jeder API-Betrag wird normalisiert, sonst würde die ING-Gebühr `4.90` zu `4.9`.

Der erste Regressionstest hat die Trade-Zahl geraten. Der echte Lauf auf der Pin-Serie hat 1 und 20 Trades ergeben, nicht 2 und 40. Die Pins stehen auf den gemessenen Zahlen.

Ein `threading.Lock` in der HTTP-Middleware hat den laufenden Server totlaufen lassen. Die Sperre ist asyncio.

Die erste Watchlist nach dem echten Abruf hat die ganze Historie materialisiert und damit die eine Request-Sperre etwa eine Minute belegt. Das ist der Fehler, den man beim Zurückwechseln vom Chart gesehen hat. Der Cache ist die Korrektur.

Browser-Prüfungen lagen oft ein React-Render hinter dem Accessibility-Baum. Maßgeblich war der Text nach dem abgeschlossenen Request, nicht der erste Schnappschuss.

## 15. Was noch nicht gut ist

Die Datenabdeckung ist lückenhaft. BAYN und CBK haben keinen gültigen Daily-Bar. Dreizehn Namen haben kein 4-Stunden-Mapping. ADA, BNB und XRP haben ein 4-Stunden-Mapping, das Twelve Data ablehnt. Dafür gibt es keinen zweiten Provider und kein Resampling. Ein erneuter Abruf wird dieselben Fehler wiederholen, bis die Quelle oder die Validierung sich ändert. Die Validierung wurde nicht gelockert, um die beiden Daily-Serien durchzuwinken.

Der erste Watchlist-Lauf nach einem vollen Update dauert einige Sekunden und blockiert in dieser Zeit die anderen Seiten. Danach ist er schnell. Ein Datenupdate über die Einstellungen blockiert die API für die gesamte Dauer, mehrere Minuten.

Der Chart eines langen Namens lädt Bars und Analyse nacheinander, jeweils die volle Serie, und hält dabei die Sperre. Für AAPL waren das zusammen etwa vier Sekunden. Die Analyse-Antwort ist groß, weil jeder Bar jeden Indikatorpunkt enthält.

Die Watchlist kann keine Spalten ausblenden und keine eigenen Indikatoren je Wertpapier aufnehmen. Beides ist gewollt, aber später.

Asset-Namen sind Symbole. Währungen der Indizes sind eine feste Tabelle im Seed, kein Stammdatenfeld aus WP1.

Der Euro-Kurs ist eine einzige Zahl ohne Datum. Eine Bewertung heute und ein damals gebuchter Trade können denselben Kurs benutzen. Vergangene Buchungen werden bei einer Kursänderung nicht neu gerechnet. Das ist so entschieden und bleibt ungenau gegenüber einem täglichen FX-Verlauf.

Ein Backtest ist ein Asset in einer Währung. Ein Vergleich über EUR, USD und GBP hinweg findet nicht statt.

Die relevanten Assets auf dem Dashboard sind eine Ableitung aus Lots, Läufen und Alerts, gedeckelt auf acht. Wer etwas anderes erwartet hat, muss das sagen. Es ist keine konfigurierbare Liste.

Die lokalen Daten enthalten Spuren der Prüfungen: die DEMO-Serie, einen DEMO-Backtest, einen Paper-Roundtrip auf DEMO mit realisiertem Gewinn 0, und die Alert-Regel „Kurs über 100“. Das liegt nur unter `data/` und ist nicht im Git.

`npm audit` hat nach dem Chart-Paket Meldungen gezeigt. Daran wurde nichts geändert.

Der Git-Remote meldet bei jedem Push, dass das Repository umgezogen ist. Der Push kommt an. Die Remote-URL wurde nicht geändert.

Es gibt keinen automatischen Start, keinen Dienst und keinen Planer. API und Oberfläche müssen von Hand laufen. Ein Update läuft nur, wenn man das Skript oder den Knopf auslöst.

## 16. Bewusst nicht gebaut

1 Stunde, Low-Code-Strategien, Scanner, eigene Watchlists, Multi-Asset-Backtest, automatisiertes Paper Trading, ein besseres Gap-Modell, Optimierung, Walk-Forward, Monte Carlo, weitere Provider, Cloud, mehrere Nutzer, KI-Strategien, ein historisches Echtgeld-Portfolio, Fibonacci- oder Elliott-Werkzeuge, E-Mail-Alerts, Live-Kurse, Broker-Anbindung. Das sind V2 und V3 aus dem Fachkonzept.

## 17. Bewertung des Freeze

Start, Tests und die fachliche Kette von der Kerze bis zum Journal sind vorhanden und lokal wiederholbar. Die Datenabdeckung ist dokumentiert und lückenhaft. V1 ist damit benutzbar zum Ansehen der geladenen Serien, zum Backtest eines einzelnen Assets, zum manuellen Buchen in Euro und zum Prüfen von Alert-Regeln auf dem letzten Daily-Bar. V1 ist nicht der Beleg, dass die Starterliste vollständig und in beiden Zeitrahmen vorliegt.

## 18. V1 selbst prüfen

API und Oberfläche wie in der README starten. Die Datenbank unter `data/` enthält bereits die Starterliste, den Abruf vom 18.10.2026, die synthetische Serie DEMO, einen DEMO-Backtest, einen Paper-Roundtrip und eine Alert-Regel. Ein frisches Verzeichnis ohne diesen Abruf zeigt leere Kurse, bis `python -m scripts.seed_starter` und `python -m scripts.run_data_update` gelaufen sind.

Sinnvolle Runde, in dieser Reihenfolge:

1. Dashboard. Es sollten 79 Assets stehen, beide Guthaben bei 10.000,00 €, DEMO unter den relevanten Assets, ein `sma_cross`-Lauf und die Regel „Kurs über 100“.
2. Watchlist. Die Tabelle soll in etwa einer Sekunde da sein, nicht minutenlang auf „wird geladen“ bleiben. AAPL hat einen Dollar-Kurs, eine Tagesänderung und SMA-Werte. BAYN und CBK haben keinen Kurs, weil ihr Daily-Abruf an der Prüfung gescheitert ist.
3. Eine Zeile anklicken. Der Chart dieses Namens öffnet sich. Zurück zur Watchlist soll wieder schnell gehen. Danach eine andere Seite öffnen, zum Beispiel Einstellungen. Sie darf nicht hängen, sobald der Chart fertig geladen hat.
4. Backtesting. Einen gespeicherten DEMO-Lauf aus der Historie laden. Kennzahlen, Equity, Journal und Kauf- oder Verkaufsmarken müssen auf derselben Seite stehen. Die Chart-Seite selbst zeigt diese Marks nicht.
5. Paper Trading. Ein Kauf in einer Nicht-Euro-Währung wird abgelehnt, solange unter den Kursen kein Euro-Kurs für diese Währung steht. Euro-Assets und DEMO lassen sich buchen. Portfolio bleibt davon unberührt.
6. Alerts. „Prüfen“ auf der vorhandenen DEMO-Regel darf das Ereignis vom 16.10.2026 nicht verdoppeln.
7. Einstellungen. Yahoo, Alpaca und Twelve Data zeigen „vorhanden“ und die Mapping-Zahlen 78, 62 und 3. Die Euro-Profile `zero`, `trade_republic` und `ing` stehen darunter. Den Knopf „Daten aktualisieren“ nur drücken, wenn kein Skript-Update läuft. Er blockiert die API für die Dauer des Abrufs.

Definition of Done aus dem Fachkonzept, mit dem Stand dieser Runde:

| Punkt | Stand | Woran du es siehst |
| --- | --- | --- |
| Reproduzierbarer Start | erfüllt | README, `uv.lock`, Qualitätsbefehle |
| Dokumentierte Datenabdeckung | erfüllt als Text, lückenhaft im Inhalt | Abschnitt 4.3 und `docs/wp1/` |
| Daily und 4 Stunden | teilweise | Daily für fast alle Starter-Assets. 4 Stunden fehlen bei 13 Namen, drei weitere 4-Stunden-Serien lehnt Twelve Data ab |
| Adjustments | erfüllt | Aktien, ETFs, Indizes `split`. Crypto `raw`. Der Backtest lehnt eine falsche Kombination ab |
| Getestete Indikatoren | erfüllt | SMA, RSI, MACD, letzter Watchlist-Punkt gleich der vollen Reihe |
| Deterministischer Backtest | erfüllt | Pin: 80 Bars ergeben 1 Trade und 9960. 1260 Bars ergeben 20 Trades und 9200 |
| Ausführung, Größe, Kosten | erfüllt | Nächstes Open, Stop-Preis, vier Größen, drei Profile |
| Kennzahlen, Equity, Drawdown, Journal, CSV | erfüllt | Backtest-Seite und `data/exports/` |
| Chart | erfüllt, mit Abweichung | Kerzen und Indikatoren. Trades liegen auf der Backtest-Seite |
| Portfolio und Paper Trading | erfüllt, manuell | Zwei Euro-Konten. Kein automatisches Strategy-Trading |
| Alerts | erfüllt, enger als der Satz im Fachkonzept | Preis und Indikator mit UND oder ODER. Keine Strategie-Signale |
| Kritische Tests und Provider-Adapter | erfüllt | 161 Backend-Tests, 21 Frontend-Tests, Adapter gegen gespeicherte Antworten |

Eine eigene Bewertung kann diese Tabelle anders setzen. Sinnvolle Urteile sind: V1 so akzeptieren, einzelne Zeilen nachziehen, oder einen Punkt zum ersten Thema von V2 machen. Die Datenzeile ist der wahrscheinlichste Streitpunkt.

## 19. Stoff für die V2-Planung

Das ist keine beschlossene Roadmap und kein WP21. V2 wird erst ein Plan, wenn du aus diesem Stoff eine Reihenfolge machst. V3 bleibt Cloud, mehrere Nutzer, KI-Strategien und ein historisches Echtgeld-Portfolio, solange du nichts davon nach vorn ziehst.

Aus dem Fachkonzept, noch ohne Rang:

- 1 Stunde
- Low-Code-Strategiebuilder, also Indikator-Perioden und Regeln in der Oberfläche
- Scanner
- Eigene Watchlist, inklusive der bei uns schon genannten Spaltenauswahl und eigener Indikatoren je Wertpapier
- Multi-Asset-Backtest
- Automatisiertes Paper Trading über mehrere Assets
- Ein besseres Gap-Modell als „Fill zum Stop-Preis“
- Optimierung, Walk-Forward, Monte Carlo
- Weitere Provider
- Steuern, im Kostenkapitel als V2+ markiert

Aus dem Bau, weil sie V1 heute begrenzen. Das sind Beobachtungen für die Planung, keine neuen Anforderungen:

- Daily von BAYN und CBK besteht die Kerzenprüfung nicht. 13 Namen haben kein 4-Stunden-Mapping. ADA, BNB und XRP scheitern bei Twelve Data. Ein V2-Anfang kann diese Lücken schließen oder sie als bekannte Ausnahmen stehen lassen.
- Chart und Analyse laden die volle Reihe und halten dabei die eine API-Sperre. Ein Datenupdate über den Knopf tut dasselbe für Minuten.
- Asset-Namen sind Symbole. Index-Währungen sind eine feste Tabelle im Seed.
- Der Euro-Kurs der manuellen Konten hat kein Datum. Ein Multi-Asset-Backtest braucht eine echte Umrechnung. Die hast du selbst auf später gelegt, solange ein Lauf nur ein Wertpapier ist.
- Die Periode von SMA, RSI und MACD ist in V1 ein Argument der Python-Strategie. Eine Oberfläche dafür war die Frage nach WP6 und ist Low-Code, also V2.

Drei Fragen reichen, um daraus einen ersten V2-Schnitt zu machen:

1. Wird die lückenhafte Datenabdeckung akzeptiert, oder ist das Schließen dieser Lücken der erste Schnitt?
2. Was soll als Nächstes bedienbar werden: die Watchlist mit eigenen Spalten und Indikatoren, Perioden in der Oberfläche, oder ein Backtest über mehrere Assets in Euro?
3. Bleiben 1 Stunde, Scanner, Optimierung und automatisches Paper Trading hinter diesem ersten Schnitt?
