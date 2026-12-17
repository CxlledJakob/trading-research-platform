export type Stamp = "REIN" | "RAUS" | "FINGER WEG" | "WARTEN" | "PRÜFEN" | "LIEGEN";

export type DeltaKind =
  | "verschaerft"
  | "umgeschrieben"
  | "ergaenzt"
  | "unveraendert"
  | "liegengeblieben";

export type HistoryEntry = {
  date: string;
  what: string;
  before?: string;
  now: string;
};

export type BookMark = {
  work: string;
  path: string;
  point: string;
  leans: "stuetzt" | "dagegen";
};

export type NameFile = {
  symbol: string;
  name: string;
  stamp: Stamp;
  hero: boolean;
  onRadar: boolean;
  decision: string;
  trigger: string;
  kill: string;
  standDate: string;
  stand: string;
  path: string;
  deltaKind: DeltaKind;
  delta: string;
  before?: string;
  history: readonly HistoryEntry[];
  books: readonly BookMark[];
  weight: string;
};

export type Sicht = "markt" | "titel" | "abwaegen" | "aenderung";

export type Voice = {
  source: string;
  role: "Stand" | "Früher" | "Buch" | "Offen";
  text: string;
  weight: string;
};

export type Claim = {
  id: string;
  title: string;
  lean: number;
  direction: string;
  voices: readonly Voice[];
};

export type ChangeRow = {
  symbol: string;
  kind: DeltaKind;
  title: string;
  before?: string;
  now: string;
  consequence: string;
};

export const DELTA_LABEL: Record<DeltaKind, string> = {
  verschaerft: "Verschärft",
  umgeschrieben: "Umgeschrieben",
  ergaenzt: "Ergänzt",
  unveraendert: "Unverändert",
  liegengeblieben: "Liegen geblieben",
};

export const LEAN_LABEL: Record<BookMark["leans"], string> = {
  stuetzt: "stützt",
  dagegen: "dagegen",
};

export const SICHTEN: readonly { id: Sicht; title: string; hint: string }[] = [
  { id: "markt", title: "Markt", hint: "Wohin, und was diese Woche eine Entscheidung ist." },
  { id: "titel", title: "Titel", hint: "Lebender Stand, was gestrichen wurde, was die Bücher sagen." },
  { id: "abwaegen", title: "Abwägen", hint: "Eine Behauptung gegen Stand, Historie und Bücher." },
  { id: "aenderung", title: "Änderung", hint: "Welche Datei sich bewegt hat, und welche tot liegen blieb." },
];

export const NAMES: readonly NameFile[] = [
  {
    symbol: "NVO",
    name: "Novo Nordisk",
    stamp: "RAUS",
    hero: true,
    onRadar: true,
    decision: "These streichen. Der Stand redet noch von Akkumulation, der Kurs hat die Zone längst verlassen.",
    trigger: "Kein Einstieg. Erst wenn der Stand neu geschrieben ist.",
    kill: "Schon passiert. Schluss unter 118.",
    standDate: "12. Okt",
    stand: "Akkumulation über 118. Die Zone ist die Arbeitsfläche. Ein tieferes Tief beendet die Idee.",
    path: "FinVault/Stände/NVO.md",
    deltaKind: "liegengeblieben",
    delta: "Kein Satz angefasst, seit der Kurs die Zone gebrochen hat.",
    before: "Akkumulation über 118.",
    history: [
      {
        date: "12. Okt",
        what: "Stand auf Akkumulation gesetzt",
        now: "Zone 118 wird die Arbeitsfläche. Darunter ist die Idee zu Ende.",
      },
      {
        date: "19. Sep",
        what: "Nur beobachtet",
        before: "Keine Zone, nur auf die Liste.",
        now: "Beobachten, noch ohne Preis.",
      },
    ],
    books: [
      {
        work: "Magee, Technische Analyse",
        path: "Bücher/Magee/Zonenbruch.md",
        point: "Eine Zone, die im Schluss verlassen wird, ist keine Akkumulation mehr.",
        leans: "dagegen",
      },
      {
        work: "Risiko, Invalidierung",
        path: "Bücher/Risiko/Invalidierung.md",
        point: "Ein widerlegter Stand bleibt widerlegt, bis ihn jemand neu schreibt.",
        leans: "dagegen",
      },
    ],
    weight: "Der lebende Stand sagt noch Akkumulation. Kurs und Bücher sagen, die Datei ist tot. Richtung: raus.",
  },
  {
    symbol: "NVDA",
    name: "NVIDIA",
    stamp: "REIN",
    hero: true,
    onRadar: true,
    decision: "Diese Woche entscheiden. Dritte Berührung, nicht noch einmal liegen lassen.",
    trigger: "Donnerstag. Tagesschluss in der Zone.",
    kill: "Tagesschluss unter der Zone, dann ist die These aufgegeben.",
    standDate: "28. Okt",
    stand: "Die Konsolidierung ist die Kaufzone. Die dritte Berührung wird genommen oder die These wird aufgegeben. Ein vierter Test steht nicht im Plan.",
    path: "FinVault/Stände/NVDA.md",
    deltaKind: "verschaerft",
    delta: "Aus „Zone beobachten“ wurde „dritte Berührung wird entschieden“.",
    before: "Zone beobachten.",
    history: [
      {
        date: "28. Okt",
        what: "Satz verschärft",
        before: "Zone beobachten, ohne Frist.",
        now: "Dritte Berührung wird entschieden. Ein vierter Test ist gestrichen.",
      },
      {
        date: "2. Okt",
        what: "Zone eingezeichnet",
        now: "Konsolidierung als Kaufzone, noch ohne Frist.",
      },
    ],
    books: [
      {
        work: "Murphy, Zonen",
        path: "Bücher/Murphy/Zonen.md",
        point: "Mehrere Tests gelten, solange der Schluss in der Zone bleibt.",
        leans: "stuetzt",
      },
      {
        work: "Murphy, Zählfolklore",
        path: "Bücher/Murphy/Zonen.md",
        point: "Die Zahl drei trägt nichts. Der Schluss trägt die Entscheidung.",
        leans: "stuetzt",
      },
    ],
    weight: "Stand und Bücher treffen sich auf dem Schluss in der Zone, nicht auf der Zahl drei. Richtung: eher rein.",
  },
  {
    symbol: "ASML",
    name: "ASML Holding",
    stamp: "REIN",
    hero: false,
    onRadar: true,
    decision: "Rein nur, wenn der Dienstagsschluss die Zone hält. Die Zählung allein reicht nicht.",
    trigger: "Dienstagsschluss über der Zone.",
    kill: "Tagesschluss darunter. Dann ist es die größere Korrektur.",
    standDate: "2. Nov",
    stand: "Der Rücksetzer ist eine Welle 2. Entschieden wird an der Zone, nicht an der Zählung.",
    path: "FinVault/Stände/ASML.md",
    deltaKind: "umgeschrieben",
    delta: "Aus „Korrektur, warten“ wurde „Ende Welle 2“.",
    before: "Korrektur, warten.",
    history: [
      {
        date: "2. Nov",
        what: "Stand umgeschrieben",
        before: "Korrektur, Zone noch offen, nicht anfassen.",
        now: "Welle 2. Die Zone entscheidet.",
      },
      {
        date: "20. Okt",
        what: "Nur die Korrektur",
        now: "Warten, keine Zählung, keine harte Zone.",
      },
    ],
    books: [
      {
        work: "Elliott, Welle 2",
        path: "Bücher/Elliott/Welle-2.md",
        point: "Eine Welle 2, die die Zone bricht, war keine Welle 2.",
        leans: "dagegen",
      },
      {
        work: "Preis vor Zählung",
        path: "Bücher/Prinzip/Preis-vor-Zaehlung.md",
        point: "Die Zone trägt das Gewicht. Die Wellenzahl trägt es nicht.",
        leans: "stuetzt",
      },
    ],
    weight: "Richtung Rein trägt die Zone. Die Wellenzählung bekommt das kleinere Gewicht.",
  },
  {
    symbol: "SIE",
    name: "Siemens",
    stamp: "REIN",
    hero: false,
    onRadar: true,
    decision: "Der Preis ist an der Stelle, die der Stand seit September nennt. Das ist der Einstieg.",
    trigger: "Wochenschluss über der Zone.",
    kill: "Wochenschluss darunter. Dann ist die Idee erledigt.",
    standDate: "19. Sep",
    stand: "Rückkauf an der September-Zone. Darüber bleiben, darunter ist die Idee zu Ende.",
    path: "FinVault/Stände/SIE.md",
    deltaKind: "unveraendert",
    delta: "Kein neuer Satz. Der Preis ist bei der Zone angekommen, die schon im Stand steht.",
    history: [
      {
        date: "19. Sep",
        what: "Zone festgeschrieben",
        before: "Beobachten, ohne Preis.",
        now: "September-Zone ist der Rückkauf.",
      },
    ],
    books: [
      {
        work: "Vorab definierte Zone",
        path: "Bücher/Prinzip/Zone-vor-dem-Kurs.md",
        point: "Gekauft wird die Zone aus dem Stand, nicht die Stimmung der Woche.",
        leans: "stuetzt",
      },
    ],
    weight: "Stand und Buch sagen dasselbe, und der Preis ist jetzt dort. Richtung: rein.",
  },
  {
    symbol: "AMZN",
    name: "Amazon",
    stamp: "FINGER WEG",
    hero: false,
    onRadar: true,
    decision: "Nicht in die laufende Korrektur kaufen. Die Zone ist noch acht Prozent weg.",
    trigger: "Erst wenn der Abstand einstellig wird.",
    kill: "Kein Kill. Es gibt noch keinen Einstieg, den man aufgeben müsste.",
    standDate: "24. Okt",
    stand: "Warten auf die markierte Zone. Vorher ist es nur ein Rücksetzer ohne Preis.",
    path: "FinVault/Stände/AMZN.md",
    deltaKind: "unveraendert",
    delta: "Stand sagt weiter warten. Der Abstand ist der ganze Inhalt.",
    history: [
      {
        date: "24. Okt",
        what: "Warten festgehalten",
        now: "Keine Käufe in die Korrektur. Zone bleibt der einzige Preis.",
      },
    ],
    books: [
      {
        work: "Zone vor dem Kurs",
        path: "Bücher/Prinzip/Zone-vor-dem-Kurs.md",
        point: "Ein Rücksetzer ohne erreichte Zone ist kein Signal.",
        leans: "stuetzt",
      },
    ],
    weight: "Stand und Buch sind sich einig. Richtung: nicht anfassen.",
  },
  {
    symbol: "CRWD",
    name: "CrowdStrike",
    stamp: "PRÜFEN",
    hero: false,
    onRadar: true,
    decision: "Gelesen, nicht handeln. Der neue Absatz nennt keinen Preis.",
    trigger: "Freitag. Entweder eine Zone nachtragen oder von der heißen Liste nehmen.",
    kill: "Keine. Ohne Zone gibt es nichts, das brechen kann.",
    standDate: "3. Nov",
    stand: "Die nächsten Tage lohnen einen Blick. Eine Kaufzone nennt der Stand nicht.",
    path: "FinVault/Stände/CRWD.md",
    deltaKind: "ergaenzt",
    delta: "Heute früh ein Absatz dazu. Keine Zone, kein Kill.",
    history: [
      {
        date: "3. Nov",
        what: "Absatz ergänzt",
        before: "Leere Datei, nur der Titel.",
        now: "Blick lohnt, Preis fehlt.",
      },
    ],
    books: [
      {
        work: "Invalidierung",
        path: "Bücher/Risiko/Invalidierung.md",
        point: "Ohne Preis, an dem die Idee scheitert, ist es noch keine These.",
        leans: "dagegen",
      },
    ],
    weight: "Der neue Absatz erzeugt Aufmerksamkeit, keine Richtung. Erst die Zone entscheidet.",
  },
  {
    symbol: "META",
    name: "Meta Platforms",
    stamp: "PRÜFEN",
    hero: false,
    onRadar: true,
    decision: "Nicht handeln. Der Stand hat keine Kante, an der er scheitern kann.",
    trigger: "Erst wenn eine Zone oder eine Aufgabe im Stand steht.",
    kill: "Fehlt. Genau das ist der offene Punkt.",
    standDate: "15. Okt",
    stand: "Der Titel bleibt interessant. Ein Preis, an dem die Idee aufgegeben wird, steht nicht in der Datei.",
    path: "FinVault/Stände/META.md",
    deltaKind: "unveraendert",
    delta: "Seit dem 15. Okt kein Satz dazu. Der Kurs läuft, die Datei sagt nichts Entscheidbares.",
    history: [
      {
        date: "15. Okt",
        what: "Notiz ohne Kante",
        now: "Interesse, keine Zone, keine Aufgabe.",
      },
    ],
    books: [
      {
        work: "Invalidierung",
        path: "Bücher/Risiko/Invalidierung.md",
        point: "Eine These ohne Aufgabe ist keine These.",
        leans: "dagegen",
      },
    ],
    weight: "Das Buch schneidet den Stand. Richtung: nicht handeln, die Datei erst scharf machen.",
  },
  {
    symbol: "AVGO",
    name: "Broadcom",
    stamp: "WARTEN",
    hero: false,
    onRadar: true,
    decision: "Nicht eigener Trade. Der Stand hängt an ASML und hat keinen eigenen Preis.",
    trigger: "Erst der Dienstag von ASML.",
    kill: "Dieselbe Zone wie ASML, nicht eine eigene.",
    standDate: "1. Nov",
    stand: "Gleiche Struktur wie ASML, etwas weiter von der Zone weg. Ein Blick, kein zweiter Einstieg.",
    path: "FinVault/Stände/AVGO.md",
    deltaKind: "ergaenzt",
    delta: "Nur ein Verweis auf den ASML-Stand. Kein eigener Satz mit einem Preis.",
    history: [
      {
        date: "1. Nov",
        what: "Verweis ergänzt",
        now: "Hängt an der ASML-Zählung, ohne eigene Zone.",
      },
    ],
    books: [
      {
        work: "Preis vor Zählung",
        path: "Bücher/Prinzip/Preis-vor-Zaehlung.md",
        point: "Ein Verweis ohne eigenen Preis bekommt kein eigenes Gewicht.",
        leans: "dagegen",
      },
    ],
    weight: "Solange ASML die Zone nicht entschieden hat, bleibt AVGO eine Fußnote.",
  },
  {
    symbol: "BTC",
    name: "Bitcoin",
    stamp: "LIEGEN",
    hero: false,
    onRadar: false,
    decision: "Liegen lassen. Die Spanne hat keinen nahen Preis, deshalb steht BTC nicht im Radar.",
    trigger: "Erst am unteren Rand der Spanne, etwa zwölf Prozent tiefer.",
    kill: "Schluss unter dem unteren Rand.",
    standDate: "18. Okt",
    stand: "Halten der Spanne. Ein Einstieg ist erst am unteren Rand vorgesehen.",
    path: "FinVault/Stände/BTC.md",
    deltaKind: "unveraendert",
    delta: "Seit vierzehn Tagen kein Satz. Der Kurs läuft in der Mitte, nicht am Rand.",
    history: [
      {
        date: "18. Okt",
        what: "Spanne beschrieben",
        now: "Kein Einstieg in der Mitte. Nur der untere Rand zählt.",
      },
    ],
    books: [
      {
        work: "Zone vor dem Kurs",
        path: "Bücher/Prinzip/Zone-vor-dem-Kurs.md",
        point: "Mitte der Spanne ist kein Signal, auch wenn der Titel in der Watchlist liegt.",
        leans: "stuetzt",
      },
    ],
    weight: "Stand und Buch sagen liegen lassen. Deshalb fehlt BTC im Radar, nicht weil er unwichtig wäre.",
  },
];

export const CLAIMS: readonly Claim[] = [
  {
    id: "nvda-dritte",
    title: "Die dritte Berührung bei NVDA wird genommen.",
    lean: 76,
    direction: "Eher so. Aber wegen des Schlusses in der Zone, nicht wegen der Zahl drei.",
    voices: [
      {
        source: "Stand, 28. Okt",
        role: "Stand",
        text: "Dritte Berührung wird entschieden. Ein vierter Test ist gestrichen.",
        weight: "trägt",
      },
      {
        source: "Dieselbe Datei, 2. Okt",
        role: "Früher",
        text: "Zone beobachten, ohne Frist.",
        weight: "überholt",
      },
      {
        source: "Murphy, Zonen",
        role: "Buch",
        text: "Mehrere Tests gelten, solange der Schluss hält. Die Zahl allein gilt nicht.",
        weight: "stützt den Schluss",
      },
      {
        source: "Zweiter Analyst",
        role: "Offen",
        text: "Noch keine Quelle. Hier wird später eine zweite Stimme gegen denselben Stand gewogen.",
        weight: "offen",
      },
    ],
  },
  {
    id: "asml-welle",
    title: "ASML ist am Ende der Welle 2.",
    lean: 42,
    direction: "Eher die Zone als die Zählung. Rein nur, wenn der Dienstagsschluss hält.",
    voices: [
      {
        source: "Stand, 2. Nov",
        role: "Stand",
        text: "Welle 2. Entschieden wird an der Zone.",
        weight: "trägt nur mit der Zone",
      },
      {
        source: "Dieselbe Datei, 20. Okt",
        role: "Früher",
        text: "Korrektur, warten, Zone noch offen.",
        weight: "überholt",
      },
      {
        source: "Elliott, Welle 2",
        role: "Buch",
        text: "Bricht die Zone, war es keine Welle 2. Die Zählung bekommt das kleinere Gewicht.",
        weight: "schneidet die Zählung",
      },
      {
        source: "Zweiter Analyst",
        role: "Offen",
        text: "Noch keine Quelle.",
        weight: "offen",
      },
    ],
  },
  {
    id: "nvo-akkumulation",
    title: "NVO sammelt noch über 118.",
    lean: 14,
    direction: "Eher nicht. Der Stand ist älter als der Bruch.",
    voices: [
      {
        source: "Stand, 12. Okt",
        role: "Stand",
        text: "Akkumulation über 118. Die Datei ist seitdem nicht angefasst worden.",
        weight: "veraltet",
      },
      {
        source: "Kurs seitdem",
        role: "Früher",
        text: "Schluss unter der Zone. Die Bedingung aus dem Stand ist eingetreten.",
        weight: "widerlegt",
      },
      {
        source: "Magee, Zonenbruch",
        role: "Buch",
        text: "Eine verlassene Zone ist keine Akkumulation mehr.",
        weight: "dagegen",
      },
      {
        source: "Zweiter Analyst",
        role: "Offen",
        text: "Noch keine Quelle. Eine zweite Stimme könnte den Stand retten, sie ist nicht da.",
        weight: "offen",
      },
    ],
  },
  {
    id: "index",
    title: "Den Index kaufen, weil er läuft.",
    lean: 12,
    direction: "Eher nicht. Stand und Bücher sagen die Zone einzelner Titel, nicht den Index.",
    voices: [
      {
        source: "Stände der Woche",
        role: "Stand",
        text: "Entscheidungen hängen an NVDA, SIE und der ASML-Zone. Der Index kommt in keiner Datei vor.",
        weight: "trägt das nicht",
      },
      {
        source: "NVO, liegen geblieben",
        role: "Früher",
        text: "Ein toter Stand im Index ändert die Richtung des Index nicht mit.",
        weight: "Gegenbeispiel",
      },
      {
        source: "Zone vor dem Kurs",
        role: "Buch",
        text: "Gekauft wird ein vorher geschriebener Preis, nicht die Bewegung des Korbs.",
        weight: "dagegen",
      },
      {
        source: "Zweiter Analyst",
        role: "Offen",
        text: "Noch keine Quelle.",
        weight: "offen",
      },
    ],
  },
];

export const CHANGES: readonly ChangeRow[] = [
  {
    symbol: "NVO",
    kind: "liegengeblieben",
    title: "Die Datei ist tot und niemand hat sie angefasst",
    before: "Akkumulation über 118.",
    now: "Derselbe Satz. Der Schluss liegt unter der Zone.",
    consequence: "Raus aus der Aufmerksamkeit, bis der Stand neu geschrieben wird.",
  },
  {
    symbol: "ASML",
    kind: "umgeschrieben",
    title: "Gestern Abend umgeschrieben",
    before: "Korrektur, warten.",
    now: "Ende Welle 2. Die Zone entscheidet.",
    consequence: "Dienstagsschluss ist der einzige Preis, der zählt.",
  },
  {
    symbol: "CRWD",
    kind: "ergaenzt",
    title: "Heute früh ergänzt, ohne Preis",
    before: "Leere Datei.",
    now: "Blick lohnt. Keine Zone.",
    consequence: "Lesen, nicht handeln. Freitag eine Zone oder runter von der Liste.",
  },
  {
    symbol: "NVDA",
    kind: "verschaerft",
    title: "Die Verschärfung ist alt. Der Preis ist jetzt da.",
    before: "Zone beobachten.",
    now: "Dritte Berührung wird entschieden. Der Kurs steht wieder in der Zone.",
    consequence: "Kein neuer Beitrag nötig. Der alte Satz ist diese Woche fällig.",
  },
  {
    symbol: "SIE",
    kind: "unveraendert",
    title: "Unverändert, und genau deshalb fällig",
    now: "September-Zone. Der Preis ist angekommen.",
    consequence: "Der Wochenschluss entscheidet. Ein neuer Text würde nichts dazutun.",
  },
];

export const QUIET_COUNT = 71;

export function stampKey(stamp: Stamp): string {
  return stamp.toLowerCase().replace(" ", "-");
}

export function isSicht(value: string | null): value is Sicht {
  return SICHTEN.some((item) => item.id === value);
}

export function isSymbol(value: string | null): value is string {
  return NAMES.some((item) => item.symbol === value);
}

export function isClaim(value: string | null): value is string {
  return CLAIMS.some((item) => item.id === value);
}

export function nameBy(symbol: string): NameFile {
  return NAMES.find((item) => item.symbol === symbol) ?? NAMES[0];
}

export function heroes(): NameFile[] {
  return NAMES.filter((item) => item.hero);
}

export function bench(): NameFile[] {
  return NAMES.filter((item) => item.onRadar && !item.hero);
}
