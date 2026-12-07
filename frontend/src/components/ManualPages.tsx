// Shows pages of the maintenance manual. The pages come from the back end, so they are the same text that "Ask the manual" searches.
import { useEffect, useState } from "react";

import { ManualPage, request } from "../api";

// Loads the manual from the back end once. It returns the pages and an error message, which is empty when everything worked.
export function useManual(apiKey: string) {
  const [pages, setPages] = useState<ManualPage[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    request<ManualPage[]>("/game/manual", apiKey)
      .then(setPages)
      .catch((problem) => setError((problem as Error).message));
  }, [apiKey]);

  return { pages, error };
}

// Shows each page as a section that can be opened and closed.
export function ManualList({ pages }: { pages: ManualPage[] }) {
  return (
    <div className="manual">
      {pages.map((page) => (
        <details key={page.page} className="manual-page">
          <summary>
            Page {page.page}: {page.title}
          </summary>
          {page.paragraphs.map((paragraph, index) => (
            <p key={index}>{paragraph}</p>
          ))}
        </details>
      ))}
    </div>
  );
}
