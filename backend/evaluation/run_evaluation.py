# Runs the test questions against two ways of searching the manual and compares them.
# Run it from the backend folder with: python -m evaluation.run_evaluation
# It prints a table and saves the same table to evaluation/results.md.
import os
import time

from app.assistant import MINIMUM_SCORE, manual_search
from app.retrieval import get_words

from .questions import QUESTIONS


# Method 1 is the TF-IDF search that the assistant really uses.
# Returns the pages it found, best first. Returns an empty list if the best score is too low, like the assistant does.
def search_with_tfidf(question):
    results = manual_search.search(question)
    if len(results) == 0 or results[0]["score"] < MINIMUM_SCORE:
        return []
    return [result["page"] for result in results]


# Method 2 is a simple baseline that only counts how many words the question and the passage share.
# It does not care how rare a word is, so it is a good way to see if TF-IDF really helps.
def search_with_word_count(question):
    question_words = set(get_words(question))

    scores = []
    for passage in manual_search.passages:
        shared = question_words.intersection(passage.word_counts.keys())
        if len(shared) > 0:
            scores.append((len(shared), passage.page_number))

    scores.sort(key=lambda item: item[0], reverse=True)

    # Lists each page once, in order of its best passage.
    pages = []
    for score, page in scores:
        if page not in pages:
            pages.append(page)
    return pages[:3]


# Runs one search method on every question and calculates the results.
def evaluate(search_method):
    answerable = 0
    top_one_correct = 0
    top_three_correct = 0
    off_topic = 0
    refused_correctly = 0
    total_time = 0

    for question, expected_page in QUESTIONS:
        start = time.perf_counter()
        pages = search_method(question)
        total_time += time.perf_counter() - start

        if expected_page is None:
            off_topic += 1
            if len(pages) == 0:
                refused_correctly += 1
        else:
            answerable += 1
            if len(pages) > 0 and pages[0] == expected_page:
                top_one_correct += 1
            if expected_page in pages:
                top_three_correct += 1

    return {
        "top_one": top_one_correct / answerable,
        "top_three": top_three_correct / answerable,
        "refused_correctly": refused_correctly / off_topic,
        "average_ms": total_time / len(QUESTIONS) * 1000,
    }


# Builds the results table as text.
def build_table():
    methods = [
        ("TF-IDF (used by the assistant)", search_with_tfidf),
        ("Plain word count (baseline)", search_with_word_count),
    ]

    answerable = len([q for q in QUESTIONS if q[1] is not None])
    lines = [
        "# Manual search evaluation",
        "",
        str(answerable)
        + " questions with a known page and "
        + str(len(QUESTIONS) - answerable)
        + " off-topic questions.",
        "",
        "| Method | Right page first | Right page in top 3 | Off-topic refused | Average time (ms) |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name, method in methods:
        result = evaluate(method)
        lines.append(
            "| "
            + name
            + " | "
            + format(result["top_one"], ".0%")
            + " | "
            + format(result["top_three"], ".0%")
            + " | "
            + format(result["refused_correctly"], ".0%")
            + " | "
            + format(result["average_ms"], ".2f")
            + " |"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    table = build_table()
    print(table)

    results_path = os.path.join(os.path.dirname(__file__), "results.md")
    with open(results_path, "w") as file:
        file.write(table + "\n")
