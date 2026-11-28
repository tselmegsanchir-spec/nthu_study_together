"""Embeddings + a small vector store. Uses sentence-transformers if installed, else TF-IDF (offline fallback)."""
import numpy as np

class Embedder:
    def __init__(self, name: str = "paraphrase-multilingual-MiniLM-L12-v2"):
        self.kind = "tfidf"
        try:
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer(name); self.kind = "st"
        except Exception:
            self.model = None
    def fit_transform(self, texts):
        if self.kind == "st":
            return np.asarray(self.model.encode(texts, normalize_embeddings=True))
        from sklearn.feature_extraction.text import TfidfVectorizer
        # char n-grams work for English and Chinese without a tokenizer
        self.vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True)
        m = self.vec.fit_transform(texts).toarray()
        return m / (np.linalg.norm(m, axis=1, keepdims=True) + 1e-9)
    def transform(self, texts):
        if self.kind == "st":
            return np.asarray(self.model.encode(texts, normalize_embeddings=True))
        m = self.vec.transform(texts).toarray()
        return m / (np.linalg.norm(m, axis=1, keepdims=True) + 1e-9)

class VectorStore:
    """In-memory cosine search. Nothing is written to disk (rule 5)."""
    def __init__(self, chunks, embedder=None):
        self.chunks = chunks
        self.emb = embedder or Embedder()
        self.mat = self.emb.fit_transform([c.text for c in chunks])
    def search(self, query: str, k: int = 4):
        q = self.emb.transform([query])[0]
        sims = self.mat @ q
        idx = np.argsort(-sims)[:k]
        return [(self.chunks[i], float(sims[i])) for i in idx]
