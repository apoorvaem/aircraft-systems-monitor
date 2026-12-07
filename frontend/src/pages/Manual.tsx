// The manual page. A person can ask a question and get the answer from the maintenance manual, or read every page.
import { useState } from "react";

import { AskResult, Source, request } from "../api";
import { ErrorMessage } from "../components/ErrorMessage";
import { ManualList, useManual } from "../components/ManualPages";

// Two passages from the same page would show the same page twice, so each page is only listed once.
function getUniquePages(sources: Source[]) {
  const pages: Source[] = [];
  for (const source of sources) {
    if (!pages.some((page) => page.page === source.page)) {
      pages.push(source);
    }
  }
  return pages;
}

type ManualProps = {
  apiKey: string;
  backName: string;
  onBack: () => void;
  clockRunning: boolean;
};

export function Manual({ apiKey, backName, onBack, clockRunning }: ManualProps) {
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<AskResult | null>(null);
  const [error, setError] = useState("");
  const [waiting, setWaiting] = useState(false);
  const { pages, error: manualError } = useManual(apiKey);

  // Sends the question to the back end and shows the answer with the manual pages that were used.
  async function ask(event: React.FormEvent) {
    event.preventDefault();
    setWaiting(true);
    try {
      setResult(await request<AskResult>("/assistant/ask", apiKey, "POST", { question }));
      setError("");
    } catch (problem) {
      setResult(null);
      setError((problem as Error).message);
    }
    setWaiting(false);
  }

  return (
    <section>
      {backName !== "" && (
        <button className="link-button" onClick={onBack}>
          Back to {backName}
        </button>
      )}
      <h1>Manual</h1>
      {backName !== "" && clockRunning && <p className="muted">The night clock keeps running while you read.</p>}
      <p className="lead">Ask a question or directly refer to the manual below.</p>

      <form onSubmit={ask} className="ask">
        <label>
          Question
          <textarea value={question} onChange={(event) => setQuestion(event.target.value)} rows={2} placeholder="Why did the fuel pump pressure drop to zero?" required />
        </label>
        <button type="submit" disabled={waiting}>
          {waiting ? "Asking..." : "Ask"}
        </button>
      </form>

      <ErrorMessage message={error} />
      {result && (
        <div className="panel" aria-live="polite">
          <p>{result.answer}</p>
          {result.sources.length > 0 && (
            <ul className="plain-list muted">
              {getUniquePages(result.sources).map((source, index) => (
                <li key={index}>
                  Page {source.page}: {source.title}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      <h2>All Pages</h2>
      <ErrorMessage message={manualError} />
      <ManualList pages={pages} />
    </section>
  );
}
