# V2 · UI1 Design-Grundlage

Stand: 31.10.2026. Erstes Paket der neuen Reihenfolge aus `wp00-baseline.md`, Abschnitt 7. Grundlage sind drei Referenzbilder des Nutzers. Gewählt wurde Richtung B „Sky Glass“.

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Richtung | B: Sky Blue `#0583C6`, Weiß, Hot Pink `#D83995`, Milchglas-Flächen auf einem weichen Farbverlauf |
| Modus | Hell und Dunkel in derselben Farbwelt. Beim ersten Öffnen folgt die App dem Betriebssystem. Umschalter System, Hell, Dunkel oben rechts. Die Wahl bleibt im Browser gespeichert |
| Schrift | überall Inter, ohne Schnörkel. Abwechslung über Fett und Normal und über Farbe |
| Motiv | abstrakte Kurslinien wie Höhenlinien, im Verlauf von Blau zu Pink, ruhig im oberen Bereich. Sie bewegen sich sehr langsam. Bei „Bewegung reduzieren“ im System stehen sie still |
| Name | bleibt vorerst „Trading Research“. Vorschläge waren Candela, Tidemark und Kairos |

Abgeleitete Regeln:

- Grün und Rot für steigend und fallend sind eigene Farben. Pink ist nie eine Verlustfarbe.
- Kerzen, Linien und Markierungen im Chart nutzen in beiden Modi dieselben Farben. Achsen und Gitter folgen dem Modus.
- Inter liegt lokal im Projekt (`@fontsource-variable/inter`). Die App lädt keine Schrift aus dem Internet.

## Tokens

| Token | Hell | Dunkel |
|---|---|---|
| `--bg` | `#eef6fb` | `#07131d` |
| `--surface` | Weiß 66 % | Weiß 5,5 % |
| `--text` | `#0a2233` | `#e8f3fa` |
| `--muted` | `#557083` | `#8ba3b4` |
| `--primary` | `#0583c6` | `#2ba3e0` |
| `--secondary` | `#d83995` | `#e4529f` |
| `--up` | `#0b8f63` | `#2bd48f` |
| `--down` | `#d33a45` | `#ff5a64` |
| `--warn` | `#a86a0c` | `#e7b547` |

`--panel` und `--accent` bleiben als Namen für die bestehenden Seiten erhalten und zeigen auf `--surface-solid` und `--primary`.

## Dateien

| Datei | Inhalt |
|---|---|
| `frontend/src/design/tokens.css` | Farben, Radien, Schatten, Hintergrund, Fokusring für beide Modi |
| `frontend/src/design/components.css` | Grundbausteine `ui-card`, `ui-btn`, `ui-chip`, `ui-segmented`, `ui-input` |
| `frontend/src/design/theme.ts` | Moduswahl, Systemfolge, Speicherung |
| `frontend/src/design/ThemeToggle.tsx` | Umschalter System, Hell, Dunkel |
| `frontend/src/design/Backdrop.tsx` | Kurslinien-Motiv |
| `frontend/src/design/palette.ts` | Chartfarben und Achsenfarben aus dem Modus |
| `frontend/src/app/shell.css`, `components/AppShell.tsx`, `main.tsx` | Motiv, Umschalter und Schrift im bestehenden Rahmen |
| Seiten-CSS, `PriceChart.tsx`, `EquityChart.tsx`, `chartData.ts`, `backtestView.ts`, `ChartPage.tsx` | feste Farben durch Tokens und Palette ersetzt |

## Tests

| Bereich | Ergebnis |
|---|---|
| `npm test -- --run` | 48 passed (46 bisher, 2 neu für die Moduswahl) |
| `npm run build` | erfolgreich, nur der bekannte Hinweis zur Chunk-Größe |

## Später

- UI2: neuer App-Rahmen und Navigation, Umschalter Research-Plattform / FinVault.
- UI3: alle Seiten auf die Grundbausteine.
