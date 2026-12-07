# Imports math for the logarithm used in the search, os to find the manual files and re to split text into words.
import math
import os
import re

# The folder that holds the manual pages. Each page is a text file.
MANUAL_FOLDER = os.path.join(os.path.dirname(os.path.dirname(__file__)), "manual")

# Very common words that do not help to find the right page, so they are ignored.
COMMON_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "can",
    "do",
    "does",
    "for",
    "from",
    "how",
    "if",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "should",
    "the",
    "then",
    "there",
    "this",
    "to",
    "was",
    "what",
    "when",
    "which",
    "why",
    "with",
    "will",
    "my",
    "i",
    "not",
    "no",
    "so",
    "that",
}


# Splits a piece of text into lowercase words and removes the common words.
# A final "s" and a final "ing" are cut off so that "pumps" and "pump", or "overheating" and "overheat", count as the same word.
def get_words(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    result = []
    for word in words:
        if word in COMMON_WORDS:
            continue
        if len(word) > 3 and word.endswith("s"):
            word = word[:-1]
        if len(word) > 5 and word.endswith("ing"):
            word = word[:-3]
        result.append(word)
    return result


# The Passage class represents one paragraph of the manual and remembers which page it came from.
class Passage:

    # Saves the page, the title and the text of the passage and counts its words.
    def __init__(self, page_number, title, text):
        self.page_number = page_number
        self.title = title
        self.text = text

        # Stores how many times each word appears in this passage.
        self.word_counts = {}
        for word in get_words(title + " " + text):
            self.word_counts[word] = self.word_counts.get(word, 0) + 1


# The ManualSearch class loads the manual and finds the passages that best match a question.
# It uses TF-IDF, which gives a high score to words that appear often in a passage but in few passages overall.
class ManualSearch:

    # Reads the manual pages from the folder and prepares the word counts for the search.
    def __init__(self, folder=MANUAL_FOLDER):
        self.passages = []

        # Reads every text file in the folder. The first line of a file is the title of the page.
        file_names = sorted(os.listdir(folder))
        page_number = 0
        for file_name in file_names:
            if not file_name.endswith(".txt"):
                continue
            page_number += 1

            with open(os.path.join(folder, file_name)) as file:
                content = file.read()

            title = content.split("\n")[0].strip()

            # Each paragraph is a passage. The first paragraph is the title line, so it is skipped.
            paragraphs = content.split("\n\n")
            for paragraph in paragraphs[1:]:
                text = paragraph.strip()
                if text != "":
                    self.passages.append(Passage(page_number, title, text))

        # Counts how many passages each word appears in.
        self.document_counts = {}
        for passage in self.passages:
            for word in passage.word_counts:
                self.document_counts[word] = self.document_counts.get(word, 0) + 1

    # Returns how rare a word is. A word that is in few passages gets a higher number.
    def get_idf(self, word):
        total = len(self.passages)
        count = self.document_counts.get(word, 0)
        return math.log((total + 1) / (count + 1)) + 1

    # Turns a set of word counts into weights, which are the count of a word multiplied by how rare the word is.
    def get_weights(self, word_counts):
        weights = {}
        for word, count in word_counts.items():
            weights[word] = count * self.get_idf(word)
        return weights

    # Measures how similar two sets of weights are, from 0 (nothing in common) to 1 (identical).
    def get_similarity(self, weights_a, weights_b):
        dot_product = 0
        for word, weight in weights_a.items():
            dot_product += weight * weights_b.get(word, 0)

        length_a = math.sqrt(sum(weight * weight for weight in weights_a.values()))
        length_b = math.sqrt(sum(weight * weight for weight in weights_b.values()))
        if length_a == 0 or length_b == 0:
            return 0
        return dot_product / (length_a * length_b)

    # Finds the passages that best match the question and returns the top ones with their scores.
    # Passages with a score of zero have nothing in common with the question, so they are left out.
    def search(self, question, top_count=3):
        question_counts = {}
        for word in get_words(question):
            question_counts[word] = question_counts.get(word, 0) + 1
        question_weights = self.get_weights(question_counts)

        results = []
        for passage in self.passages:
            score = self.get_similarity(question_weights, self.get_weights(passage.word_counts))
            if score > 0:
                results.append(
                    {
                        "page": passage.page_number,
                        "title": passage.title,
                        "text": passage.text,
                        "score": round(score, 3),
                    }
                )

        results.sort(key=lambda result: result["score"], reverse=True)
        return results[:top_count]
