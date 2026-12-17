import { DELTA_LABEL, LEAN_LABEL, type NameFile } from "./vaultModel";

export function FileSheet({ file }: { file: NameFile }) {
  return (
    <div className="file-sheet">
      <section className="stand-sheet">
        <header>
          <p>Lebender Stand · {file.standDate}</p>
          <code>{file.path}</code>
        </header>
        <p className="stand-text">{file.stand}</p>
        <p className={`delta delta-${file.deltaKind}`}>
          <strong>{DELTA_LABEL[file.deltaKind]}.</strong> {file.delta}
        </p>
        {file.before ? (
          <p className="before">
            Vorher: <s>{file.before}</s>
          </p>
        ) : null}
      </section>
      <section className="history-sheet">
        <h3>Historie der Datei</h3>
        <ol>
          {file.history.map((entry) => (
            <li key={`${file.symbol}-${entry.date}`}>
              <span>{entry.date}</span>
              <strong>{entry.what}</strong>
              {entry.before ? <s>{entry.before}</s> : null}
              <em>{entry.now}</em>
            </li>
          ))}
        </ol>
      </section>
      <section className="book-sheet">
        <h3>Bücher dazu</h3>
        <ul>
          {file.books.map((book) => (
            <li key={book.path + book.point}>
              <span className={`lean lean-${book.leans}`}>{LEAN_LABEL[book.leans]}</span>
              <strong>{book.work}</strong>
              <p>{book.point}</p>
              <code>{book.path}</code>
            </li>
          ))}
        </ul>
        <div className="next-analyst">
          <strong>Zweiter Analyst</strong>
          <p>Noch keine Quelle. Dieselbe Datei wird später gegen eine zweite Stimme gewogen.</p>
        </div>
      </section>
      <p className="weight-line">{file.weight}</p>
    </div>
  );
}
