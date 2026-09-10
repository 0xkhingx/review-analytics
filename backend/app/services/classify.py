"""Wk2 sync baseline: TF-IDF + logistic regression (tiny seed corpus).
Swap to DistilBERT later behind the same classify_sentiment() signature.
Wk5: keyword-rule weak labels for fixed taxonomy + sBERT/HDBSCAN hook (lazy import)."""
import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

SEED = [
    ("love it, amazing quality and fast delivery", "positive"),
    ("great support, very happy", "positive"),
    ("excellent value, highly recommend", "positive"),
    ("terrible, broken on arrival", "negative"),
    ("awful support, never again", "negative"),
    ("overpriced and slow delivery", "negative"),
    ("it was okay, nothing special", "neutral"),
    ("average quality, fine for the price", "neutral"),
]
_vec = TfidfVectorizer(max_features=2000, ngram_range=(1, 2))
_X = _vec.fit_transform([t for t, _ in SEED])
_clf = LogisticRegression(max_iter=500).fit(_X, [s for _, s in SEED])

TOPIC_RULES = {
    "delivery": ["deliver", "shipping", "arriv", "late", "courier", "tracking"],
    "pricing": ["price", "pricing", "expensive", "cheap", "overpriced", "discount", "cost"],
    "support": ["support", "service", "help", "agent", "refund", "contact"],
    "quality": ["quality", "broken", "defect", "durable", "material", "build"],
}


def classify_sentiment(text: str) -> tuple[str, float]:
    p = _clf.predict_proba(_vec.transform([text]))[0]
    labels = list(_clf.classes_)
    i = int(p.argmax())
    return labels[i], float(p[i])


def classify_topics(text: str) -> list[str]:
    t = text.lower()
    hits = [k for k, kws in TOPIC_RULES.items() if any(w in t for w in kws)]
    return hits or ["other"]


def discover_clusters(texts: list[str], min_cluster_size: int = 5) -> list[int]:
    """Open topic discovery: sBERT + HDBSCAN, KMeans fallback. Returns cluster ids (-1 = noise)."""
    if not texts:
        return []
    try:
        from sentence_transformers import SentenceTransformer
        import hdbscan

        emb = SentenceTransformer("all-MiniLM-L6-v2").encode(texts, show_progress_bar=False)
        labels = hdbscan.HDBSCAN(min_cluster_size=min_cluster_size).fit_predict(emb)
        return [int(x) for x in labels]
    except Exception:
        try:
            from sentence_transformers import SentenceTransformer
            from sklearn.cluster import KMeans

            emb = SentenceTransformer("all-MiniLM-L6-v2").encode(texts, show_progress_bar=False)
            k = max(2, min(8, len(texts) // 10))
            return [int(x) for x in KMeans(n_clusters=k, n_init=10).fit_predict(emb)]
        except Exception:
            return [-1] * len(texts)  # offline/dev fallback — topics still work via rules
