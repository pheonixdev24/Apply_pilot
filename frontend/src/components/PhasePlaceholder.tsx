interface Props {
  title: string;
  phase: number;
  summary: string;
}

export default function PhasePlaceholder({ title, phase, summary }: Props) {
  return (
    <>
      <h1>{title}</h1>
      <section className="panel">
        <p>
          <span className="status idle">Not built yet</span>
        </p>
        <p>{summary}</p>
        <p className="muted">This screen is planned for Phase {phase}. Nothing here is simulated.</p>
      </section>
    </>
  );
}
