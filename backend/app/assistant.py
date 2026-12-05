# Imports os to read the API key, httpx to call the language model and the manual search from retrieval.py.
import os

import httpx

from .retrieval import ManualSearch

# The manual is loaded one time when the application starts.
manual_search = ManualSearch()

# If the best passage scores lower than this, the manual probably does not answer the question.
MINIMUM_SCORE = 0.15

# The message that is returned when the manual does not have an answer.
NOT_FOUND_MESSAGE = "I could not find this in the manual."


# Asks a language model to answer the question by using only the passages that were found.
# This is only used when an ANTHROPIC_API_KEY is set. Returns None if the call fails.
def ask_language_model(question, passages):
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return None

    # Puts the passages into one block of text, each one labelled with its page number.
    manual_text = ""
    for passage in passages:
        manual_text += "[Page " + str(passage["page"]) + ": " + passage["title"] + "]\n" + passage["text"] + "\n\n"

    instructions = (
        "You help with a simulated aircraft monitoring project. Answer the question using only the manual "
        "passages below. After each statement, cite the page like [Page 3]. If the passages do not answer "
        "the question, say that you could not find it in the manual.\n\n"
        "Manual passages:\n" + manual_text + "Question: " + question
    )

    try:
        response = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"},
            json={
                "model": os.getenv("ASSISTANT_MODEL", "claude-sonnet-5-5"),
                "max_tokens": 400,
                "messages": [{"role": "user", "content": instructions}],
            },
            timeout=30,
        )
        response.raise_for_status()
        return response.json()["content"][0]["text"]
    except Exception:
        # If the call fails for any reason, the caller uses the passages from the manual instead.
        return None


# Answers a question about the aircraft systems by using the manual.
# extra_words can be the names of the sensors that have open events, so the search looks at the current problem.
def answer_question(question, extra_words=""):
    passages = manual_search.search(question + " " + extra_words)

    # If nothing matches well enough, say so instead of making up an answer.
    if len(passages) == 0 or passages[0]["score"] < MINIMUM_SCORE:
        return {"answer": NOT_FOUND_MESSAGE, "sources": [], "used_language_model": False}

    sources = []
    for passage in passages:
        sources.append({"page": passage["page"], "title": passage["title"], "score": passage["score"]})

    model_answer = ask_language_model(question, passages)
    if model_answer is not None:
        return {"answer": model_answer, "sources": sources, "used_language_model": True}

    # Without a language model, the answer is the best passage from the manual with its page number.
    best = passages[0]
    answer = best["text"] + " [Page " + str(best["page"]) + ": " + best["title"] + "]"
    return {"answer": answer, "sources": sources, "used_language_model": False}
