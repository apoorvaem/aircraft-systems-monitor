# Tests for the evaluation of the manual search.
from evaluation.questions import QUESTIONS
from evaluation.run_evaluation import evaluate, search_with_tfidf, search_with_word_count


# There should be 20 questions, and some of them should have no answer in the manual.
def test_there_are_twenty_questions_and_some_are_off_topic():
    assert len(QUESTIONS) == 20
    assert len([q for q in QUESTIONS if q[1] is None]) == 4


# The search that the assistant uses should find the right page first for most questions.
# This test is here so that a change to the search that makes it worse will be noticed.
def test_tfidf_search_finds_the_right_page_for_most_questions():
    result = evaluate(search_with_tfidf)
    assert result["top_one"] >= 0.85
    assert result["refused_correctly"] == 1.0


# TF-IDF should refuse off-topic questions at least as well as the simple baseline.
def test_tfidf_refuses_off_topic_questions_better_than_the_baseline():
    assert evaluate(search_with_tfidf)["refused_correctly"] >= evaluate(search_with_word_count)["refused_correctly"]
