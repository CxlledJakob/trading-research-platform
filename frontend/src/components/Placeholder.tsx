type PlaceholderProps = {
  title: string;
  text: string;
};

export function Placeholder({ title, text }: PlaceholderProps) {
  return (
    <section className="page">
      <h1>{title}</h1>
      <p>{text}</p>
    </section>
  );
}
