"""
Deduplication.

Two layers:
  1. Exact URL dedup (cheap, catches the same page returned by two sources).
  2. Near-duplicate text dedup using TF-IDF cosine similarity (catches the
     same content mirrored on different URLs, e.g. syndicated news).

Irrelevant-content filtering: documents whose snippet/text has near-zero
similarity to the ORIGINAL QUERY are dropped -- this is what keeps a
generic web search from polluting the summary with off-topic pages.
"""

from typing import List, Dict

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from config import DEDUP_SIMILARITY_THRESHOLD


def _text_of(doc: Dict) -> str:
    return (doc.get("full_text") or doc.get("snippet") or "")


def dedupe_and_filter(documents: List[Dict], query: str,
                       relevance_floor: float = 0.05) -> List[Dict]:
    if not documents:
        return []

    # 1. exact URL dedup
    seen_urls = set()
    unique = []
    for d in documents:
        u = d.get("url")
        if u and u in seen_urls:
            continue
        seen_urls.add(u)
        unique.append(d)

    if len(unique) <= 1:
        return unique

    texts = [_text_of(d) or " " for d in unique]

    # 2. relevance filter -- compare each doc to the query
    vectorizer = TfidfVectorizer(stop_words="english")
    tfidf = vectorizer.fit_transform([query] + texts)
    query_vec = tfidf[0:1]
    doc_vecs = tfidf[1:]
    relevance_scores = cosine_similarity(query_vec, doc_vecs)[0]

    relevant = [(doc, texts[i], relevance_scores[i])
                for i, doc in enumerate(unique) if relevance_scores[i] >= relevance_floor]

    if not relevant:
        # nothing cleared the bar -- better to return everything than nothing
        relevant = [(doc, texts[i], relevance_scores[i]) for i, doc in enumerate(unique)]

    # 3. near-duplicate removal among the surviving docs
    survivors = []
    survivor_texts = []
    for doc, text, score in sorted(relevant, key=lambda x: -x[2]):
        if not survivor_texts:
            survivors.append(doc)
            survivor_texts.append(text)
            continue
        vec = TfidfVectorizer(stop_words="english").fit(survivor_texts + [text])
        matrix = vec.transform(survivor_texts + [text])
        sims = cosine_similarity(matrix[-1:], matrix[:-1])[0]
        if max(sims) < DEDUP_SIMILARITY_THRESHOLD:
            survivors.append(doc)
            survivor_texts.append(text)

    return survivors
