interface Props {
  message: string | null;
  details?: string[];
}

export default function ErrorBox({ message, details = [] }: Props) {
  if (!message) return null;
  const extra = details.filter((item) => item !== message);
  return (
    <div className="error-box" role="alert">
      {message}
      {extra.length > 0 && (
        <ul>
          {extra.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
