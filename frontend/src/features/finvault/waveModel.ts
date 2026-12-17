import type { Stamp } from "./vaultModel";

export type WaveId = "1" | "2" | "3" | "4" | "5" | "A" | "B" | "C";

export type Point = { x: number; y: number };

export type Rider = {
  symbol: string;
  name: string;
  wave: WaveId;
  /** Position along that wave, from its start to its end. */
  t: number;
  place: string;
  stamp: Stamp;
};

export type RuleState = "hält" | "offen" | "bricht";

export type CountRule = {
  name: string;
  state: RuleState;
  detail: string;
};

export type CountChart = {
  symbol: string;
  degree: string;
  headline: string;
  points: readonly { x: number; y: number; label: string; projected?: boolean }[];
  fibs: readonly { y: number; label: string }[];
  killY: number;
  theory: number;
  theoryWhy: string;
  analyst: string;
  rules: readonly CountRule[];
};

export type Band = {
  label: string;
  top: number;
  height: number;
  sources: number;
};

export type OrbitBody = {
  symbol: string;
  name: string;
  x: number;
  y: number;
  tail: readonly Point[];
  heading: string;
  bands: readonly Band[];
};

export const WAVES: readonly { id: WaveId; title: string; hint: string; group: "impuls" | "korrektur" }[] = [
  { id: "1", title: "Welle 1", hint: "Der erste Anstieg. Hier wird nicht mehr gekauft.", group: "impuls" },
  { id: "2", title: "Welle 2", hint: "Der Rücksetzer, der den Trend nicht bricht.", group: "impuls" },
  { id: "3", title: "Welle 3", hint: "Der lange Impuls. Der Einstieg liegt schon hinter uns.", group: "impuls" },
  { id: "4", title: "Welle 4", hint: "Die zweite Korrektur. Klassische Kaufstelle, wenn sie fertig ist.", group: "impuls" },
  { id: "5", title: "Welle 5", hint: "Der letzte Schub. Danach kann die ABC-Korrektur kommen.", group: "impuls" },
  { id: "A", title: "Welle A", hint: "Fünf runter, sobald 5 fertig ist.", group: "korrektur" },
  { id: "B", title: "Welle B", hint: "Gegenlauf. Oft die Falle.", group: "korrektur" },
  { id: "C", title: "Welle C", hint: "Das Ende der Korrektur, wenn der Count hält.", group: "korrektur" },
];

/** Leitcount. Y wächst nach unten, ein kleineres Y ist der höhere Preis. */
export const MARKET: readonly Point[] = [
  { x: 36, y: 430 },
  { x: 130, y: 250 },
  { x: 200, y: 340 },
  { x: 360, y: 70 },
  { x: 450, y: 190 },
  { x: 560, y: 40 },
  { x: 700, y: 230 },
  { x: 830, y: 110 },
  { x: 1060, y: 360 },
];

export function waveIndex(id: WaveId): number {
  return WAVES.findIndex((wave) => wave.id === id) + 1;
}

export const RIDERS: readonly Rider[] = [
  {
    symbol: "ASML",
    name: "ASML Holding",
    wave: "2",
    t: 0.9,
    place: "spät in c von 2",
    stamp: "REIN",
  },
  {
    symbol: "AVGO",
    name: "Broadcom",
    wave: "2",
    t: 0.58,
    place: "Mitte von c, hängt an ASML",
    stamp: "WARTEN",
  },
  {
    symbol: "NVDA",
    name: "NVIDIA",
    wave: "4",
    t: 0.92,
    place: "dritte Berührung, Ende von c",
    stamp: "REIN",
  },
  {
    symbol: "SIE",
    name: "Siemens",
    wave: "4",
    t: 0.74,
    place: "an der Zone aus dem Stand",
    stamp: "REIN",
  },
  {
    symbol: "AMZN",
    name: "Amazon",
    wave: "4",
    t: 0.22,
    place: "noch in a, Zone nicht erreicht",
    stamp: "FINGER WEG",
  },
];

const FIVE_UP: readonly Point[] = [
  { x: 60, y: 430 },
  { x: 200, y: 250 },
  { x: 310, y: 330 },
  { x: 560, y: 70 },
  { x: 690, y: 190 },
  { x: 940, y: 40 },
];

const FIVE_DOWN: readonly Point[] = [
  { x: 60, y: 70 },
  { x: 200, y: 230 },
  { x: 320, y: 150 },
  { x: 560, y: 400 },
  { x: 700, y: 290 },
  { x: 940, y: 470 },
];

const THREE_UP: readonly Point[] = [
  { x: 70, y: 420 },
  { x: 320, y: 160 },
  { x: 500, y: 280 },
  { x: 940, y: 70 },
];

export const SUB: Record<WaveId, { kicker: string; points: readonly Point[]; legs: readonly string[] }> = {
  "1": {
    kicker: "Subwellen i bis v. Der Anstieg ist vorbei, deshalb liegt hier niemand aus der Liste.",
    points: FIVE_UP,
    legs: ["i", "ii", "iii", "iv", "v"],
  },
  "2": {
    kicker: "Subwellen a, b, c. Der Kauf sitzt am Ende von c, nicht in a.",
    points: [
      { x: 80, y: 120 },
      { x: 300, y: 380 },
      { x: 480, y: 210 },
      { x: 900, y: 440 },
    ],
    legs: ["a", "b", "c"],
  },
  "3": {
    kicker: "Subwellen i bis v. Welle 3 ist die längste. Der Einstieg war am Ende von 2.",
    points: FIVE_UP,
    legs: ["i", "ii", "iii", "iv", "v"],
  },
  "4": {
    kicker: "Subwellen a, b, c. NVDA steht am Ende von c, AMZN ist noch in a.",
    points: [
      { x: 80, y: 90 },
      { x: 280, y: 360 },
      { x: 500, y: 180 },
      { x: 900, y: 420 },
    ],
    legs: ["a", "b", "c"],
  },
  "5": {
    kicker: "Subwellen i bis v. Letzter Schub. Erst wenn v fertig ist, beginnt A.",
    points: FIVE_UP,
    legs: ["i", "ii", "iii", "iv", "v"],
  },
  A: {
    kicker: "Welle A als fünf runter. Die Korrektur, die nach Welle 5 kommen kann. Noch ohne Titel aus der Liste.",
    points: FIVE_DOWN,
    legs: ["i", "ii", "iii", "iv", "v"],
  },
  B: {
    kicker: "Welle B als a-b-c nach oben. Sie läuft gegen den Korrekturtrend und ist oft die Falle.",
    points: THREE_UP,
    legs: ["a", "b", "c"],
  },
  C: {
    kicker: "Welle C als fünf runter. Hier würde die Korrektur enden, wenn der Count hält.",
    points: FIVE_DOWN,
    legs: ["i", "ii", "iii", "iv", "v"],
  },
};

const SUB_PLACE: Record<string, { leg: number; t: number }> = {
  ASML: { leg: 2, t: 0.88 },
  AVGO: { leg: 2, t: 0.42 },
  NVDA: { leg: 2, t: 0.9 },
  SIE: { leg: 2, t: 0.66 },
  AMZN: { leg: 0, t: 0.35 },
};

export const CHARTS: Record<string, CountChart> = {
  ASML: {
    symbol: "ASML",
    degree: "Zwischengrad · Ende Welle 2",
    headline: "Eher eine 2. Der Schluss entscheidet, nicht die Zählung.",
    points: [
      { x: 70, y: 340, label: "0" },
      { x: 250, y: 80, label: "1" },
      { x: 520, y: 230, label: "2" },
      { x: 760, y: 50, label: "3", projected: true },
    ],
    fibs: [
      { y: 210, label: "50 %" },
      { y: 241, label: "61,8 %" },
    ],
    killY: 340,
    theory: 72,
    theoryWhy: "Der Rücklauf liegt zwischen 50 und 62 Prozent und unter dem Start. Welle 3 ist noch Projektion.",
    analyst: "Eine Stimme schreibt seit gestern Welle 2. Die zweite Stimme fehlt, also wiegt sie nicht mit.",
    rules: [
      { name: "Welle 2 bleibt über dem Start", state: "hält", detail: "Kein Schluss unter 0." },
      { name: "Rücklauf 50 bis 62 Prozent", state: "hält", detail: "Der Stand nennt genau diese Zone." },
      { name: "Welle 3 nicht die kürzeste", state: "offen", detail: "Gibt es erst, wenn 3 gelaufen ist." },
      { name: "Welle 4 überlappt Welle 1 nicht", state: "offen", detail: "Liegt zwei Wellen weiter." },
    ],
  },
  AVGO: {
    symbol: "AVGO",
    degree: "Zwischengrad · hängt an ASML",
    headline: "Dieselbe 2, früher drin. Kein eigener Preis.",
    points: [
      { x: 70, y: 330, label: "0" },
      { x: 260, y: 90, label: "1" },
      { x: 430, y: 200, label: "2" },
      { x: 760, y: 60, label: "3", projected: true },
    ],
    fibs: [{ y: 238, label: "61,8 %" }],
    killY: 330,
    theory: 48,
    theoryWhy: "Die Form ähnelt ASML, der eigene Stand hat keinen Preis. Die Theorie gibt der Kopie weniger Gewicht.",
    analyst: "Keine eigene Stimme. Der Verweis auf ASML zählt nicht als zweite Analyse.",
    rules: [
      { name: "Welle 2 bleibt über dem Start", state: "hält", detail: "Bisher." },
      { name: "Eigener Preis im Stand", state: "bricht", detail: "Nur ein Verweis, keine Zone." },
      { name: "Welle 3 nicht die kürzeste", state: "offen", detail: "Noch Projektion." },
    ],
  },
  NVDA: {
    symbol: "NVDA",
    degree: "Zwischengrad · Ende Welle 4",
    headline: "Eher das Ende von 4. Die dritte Berührung ist der Test, nicht der Beweis.",
    points: [
      { x: 60, y: 300, label: "0" },
      { x: 180, y: 120, label: "1" },
      { x: 280, y: 200, label: "2" },
      { x: 520, y: 60, label: "3" },
      { x: 680, y: 190, label: "4" },
      { x: 800, y: 40, label: "5", projected: true },
    ],
    fibs: [{ y: 176, label: "38,2 % von 3" }],
    killY: 200,
    theory: 70,
    theoryWhy: "Welle 3 ist die längste, Welle 4 überlappt Welle 1 nicht. Der Schluss in der Zone fehlt noch.",
    analyst: "Der Stand vom 28. Oktober verlangt die Entscheidung und nennt keine Wellenzahl. Die Theorie liefert die 4.",
    rules: [
      { name: "Welle 3 ist die längste", state: "hält", detail: "Länger als 1 und als die Projektion von 5." },
      { name: "Welle 4 überlappt Welle 1 nicht", state: "hält", detail: "Das Tief bleibt über dem Hoch von 1." },
      { name: "Schluss in der Zone", state: "offen", detail: "Donnerstag. Vorher ist es eine Lage, kein Abschluss." },
    ],
  },
  SIE: {
    symbol: "SIE",
    degree: "Zwischengrad · Welle 4 an der Zone",
    headline: "Die Zone aus dem September ist das 4er-Tief. Der Wochenschluss fehlt.",
    points: [
      { x: 70, y: 320, label: "0" },
      { x: 200, y: 140, label: "1" },
      { x: 300, y: 210, label: "2" },
      { x: 500, y: 80, label: "3" },
      { x: 660, y: 200, label: "4" },
      { x: 800, y: 60, label: "5", projected: true },
    ],
    fibs: [{ y: 196, label: "Zone aus dem Stand" }],
    killY: 230,
    theory: 66,
    theoryWhy: "Die Lage passt zu einer 4. Ein neuer Text würde nichts ändern, der Schluss schon.",
    analyst: "Der Stand nennt die Zone und keine Welle. Theorie und Datei treffen sich auf dem Preis.",
    rules: [
      { name: "Welle 4 überlappt Welle 1 nicht", state: "hält", detail: "Knapp, aber gehalten." },
      { name: "Wochenschluss über der Zone", state: "offen", detail: "Das ist die Aufgabe aus dem Stand." },
    ],
  },
  AMZN: {
    symbol: "AMZN",
    degree: "Zwischengrad · früh in Welle 4",
    headline: "Eine 4 kann es werden. Der Preis ist nicht am Ende.",
    points: [
      { x: 70, y: 300, label: "0" },
      { x: 200, y: 100, label: "1" },
      { x: 300, y: 180, label: "2" },
      { x: 520, y: 50, label: "3" },
      { x: 640, y: 140, label: "a" },
      { x: 800, y: 240, label: "c", projected: true },
    ],
    fibs: [{ y: 230, label: "Zone, noch nicht da" }],
    killY: 300,
    theory: 40,
    theoryWhy: "Zu früh, um das Ende von 4 zu behaupten. Acht Prozent Abstand sind der Abzug an der Wahrscheinlichkeit.",
    analyst: "Der Stand sagt warten. Die Theorie sagt dasselbe und gibt der frühen 4 kein Kaufgewicht.",
    rules: [
      { name: "Ende von 4 erreicht", state: "bricht", detail: "Die Zone liegt noch unter dem Preis." },
      { name: "Welle 3 ist die längste", state: "hält", detail: "Der Impuls davor ist sauber." },
    ],
  },
  NVO: {
    symbol: "NVO",
    degree: "Count aufgegeben",
    headline: "Das war eine 2, bis der Schluss den Start gebrochen hat. Jetzt ist es keine.",
    points: [
      { x: 70, y: 200, label: "0" },
      { x: 240, y: 80, label: "1" },
      { x: 520, y: 280, label: "Bruch" },
    ],
    fibs: [{ y: 200, label: "Start, verloren" }],
    killY: 200,
    theory: 8,
    theoryWhy: "Eine 2, die den Start im Schluss unterschreitet, ist keine 2. Die Datei hat das nicht nachgezogen.",
    analyst: "Die einzige Stimme schweigt seit dem Bruch. Schweigen wiegt nicht gegen eine gebrochene Regel.",
    rules: [
      { name: "Welle 2 bleibt über dem Start", state: "bricht", detail: "Schluss unter 0." },
      { name: "Stand nachgezogen", state: "bricht", detail: "Die Datei sagt noch Akkumulation." },
    ],
  },
};

export const ORBIT: readonly OrbitBody[] = [
  {
    symbol: "ASML",
    name: "ASML Holding",
    x: 68,
    y: 58,
    tail: [
      { x: 18, y: 24 },
      { x: 40, y: 42 },
      { x: 68, y: 58 },
    ],
    heading: "Seit dem 20. Oktober aus dem Warten ins Nehmen gelaufen. Der Schweif ist der umgeschriebene Stand.",
    bands: [
      { label: "50-Prozent-Rücklauf", top: 18, height: 10, sources: 1 },
      { label: "61,8 und die Zone aus dem Stand", top: 36, height: 16, sources: 3 },
      { label: "Buch: Preis vor der Zählung", top: 38, height: 12, sources: 2 },
    ],
  },
  {
    symbol: "NVDA",
    name: "NVIDIA",
    x: 78,
    y: 70,
    tail: [
      { x: 28, y: 22 },
      { x: 52, y: 48 },
      { x: 78, y: 70 },
    ],
    heading: "Die Verschärfung vom 28. Oktober hat den Punkt nach oben rechts gezogen. Der Preis ist jetzt dort.",
    bands: [
      { label: "38,2 von Welle 3", top: 28, height: 12, sources: 1 },
      { label: "Zone der dritten Berührung", top: 42, height: 18, sources: 3 },
    ],
  },
  {
    symbol: "SIE",
    name: "Siemens",
    x: 60,
    y: 46,
    tail: [
      { x: 46, y: 36 },
      { x: 60, y: 46 },
    ],
    heading: "Wenig Bewegung. Der Stand ist alt, der Preis ist zur Zone gekommen, der Punkt ist nach rechts gerückt.",
    bands: [
      { label: "September-Zone", top: 40, height: 20, sources: 3 },
    ],
  },
  {
    symbol: "AVGO",
    name: "Broadcom",
    x: 36,
    y: 40,
    tail: [
      { x: 12, y: 16 },
      { x: 36, y: 40 },
    ],
    heading: "Mitgezogen von ASML, nicht aus eigenem Preis. Näher an der Mitte als an der Entscheidung.",
    bands: [{ label: "Nur der Verweis, keine eigene Zone", top: 44, height: 10, sources: 1 }],
  },
  {
    symbol: "AMZN",
    name: "Amazon",
    x: 54,
    y: -36,
    tail: [
      { x: 22, y: -8 },
      { x: 40, y: -22 },
      { x: 54, y: -36 },
    ],
    heading: "Die Korrektur läuft, die Regeln für ein Ende sind nicht erfüllt. Der Punkt sinkt, statt zu drehen.",
    bands: [{ label: "Zone, acht Prozent tiefer", top: 62, height: 14, sources: 2 }],
  },
  {
    symbol: "NVO",
    name: "Novo Nordisk",
    x: -42,
    y: -64,
    tail: [
      { x: 24, y: 28 },
      { x: 4, y: -8 },
      { x: -42, y: -64 },
    ],
    heading: "Im Oktober noch oben. Der Bruch hat den Punkt durch die Mitte nach unten links geworfen.",
    bands: [{ label: "Start der 2, verloren", top: 70, height: 12, sources: 1 }],
  },
  {
    symbol: "CRWD",
    name: "CrowdStrike",
    x: -6,
    y: 10,
    tail: [
      { x: -6, y: 0 },
      { x: -6, y: 10 },
    ],
    heading: "Heute ergänzt, ohne Welle und ohne Preis. Der Punkt bleibt an der Mitte.",
    bands: [],
  },
  {
    symbol: "META",
    name: "Meta Platforms",
    x: -24,
    y: -8,
    tail: [{ x: -24, y: -8 }],
    heading: "Keine Kante im Stand, also keine Bahn. Ein Punkt ohne Schweif ist keine These.",
    bands: [],
  },
];

export function isWave(value: string | null): value is WaveId {
  return WAVES.some((wave) => wave.id === value);
}

export function lineThrough(points: readonly Point[]): string {
  return points.map((point, index) => `${index === 0 ? "M" : "L"}${point.x} ${point.y}`).join(" ");
}

export function along(from: Point, to: Point, t: number): Point {
  return {
    x: from.x + (to.x - from.x) * t,
    y: from.y + (to.y - from.y) * t,
  };
}

export function ridersOn(wave: WaveId): Rider[] {
  return RIDERS.filter((rider) => rider.wave === wave);
}

export function subPosition(symbol: string, points: readonly Point[]): Point | null {
  const place = SUB_PLACE[symbol];
  if (!place || place.leg + 1 >= points.length) {
    return null;
  }
  return along(points[place.leg], points[place.leg + 1], place.t);
}

export function chartOf(symbol: string): CountChart | null {
  return CHARTS[symbol] ?? null;
}

export function orbitOf(symbol: string): OrbitBody | undefined {
  return ORBIT.find((body) => body.symbol === symbol);
}

export function readingOf(body: OrbitBody): { corner: string; says: string } {
  if (Math.abs(body.x) < 30 && Math.abs(body.y) < 22) {
    return {
      corner: "Mitte",
      says: "Noch keine Welle. Ohne Preis im Stand gibt es keine Ecke und deshalb keinen Kauf.",
    };
  }
  if (body.x >= 0 && body.y >= 0) {
    return {
      corner: "Oben rechts",
      says: "Der Preis ist an der Stelle, die der Count meint, und die Regeln halten. Das ist die Kaufecke.",
    };
  }
  if (body.x < 0 && body.y >= 0) {
    return {
      corner: "Oben links",
      says: "Der Trend hält, der Einstieg liegt aber nicht mehr am Preis. Zuschauen, nicht neu kaufen.",
    };
  }
  if (body.x >= 0 && body.y < 0) {
    return {
      corner: "Unten rechts",
      says: "Es korrigiert schon. Die Regeln für ein Ende sind nicht erfüllt. Finger weg, bis die Zone da ist.",
    };
  }
  return {
    corner: "Unten links",
    says: "Eine Regel ist gebrochen. Der Count gilt nicht mehr. Raus, bis ihn jemand neu schreibt.",
  };
}
