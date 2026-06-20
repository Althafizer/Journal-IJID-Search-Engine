import sys
import os
import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import NearestNeighbors
from sklearn.metrics.pairwise import cosine_similarity


def _resource_path(relative_path):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative_path)


class SearchEngine:
    def __init__(self):
        csv_path = _resource_path('dataset/artikel_ijid_final_preprocessed.csv')
        self.df = pd.read_csv(csv_path).fillna('')

        # Prefer Judul_Clean for indexing; fall back to lowercase judul
        self.df['_index'] = self.df['Judul_Clean'].where(
            self.df['Judul_Clean'] != '', self.df['judul'].str.lower()
        )
        self.documents = self.df['_index'].tolist()

        self.vectorizer = TfidfVectorizer()
        self.tfidf_matrix = self.vectorizer.fit_transform(self.documents)
        self.vocab_index = {t: i for i, t in enumerate(self.vectorizer.get_feature_names_out())}

        self.nn_model = NearestNeighbors(metric='euclidean', algorithm='brute')
        self.nn_model.fit(self.tfidf_matrix)

    def _row(self, idx, score):
        row = self.df.iloc[idx]
        return {
            'judul': row['judul'] or row['_index'],
            'url': row['article_url'],
            'score': round(float(score), 4),
        }

    def search_vsm(self, query, top_n=20):
        qvec = self.vectorizer.transform([query])
        scores = cosine_similarity(qvec, self.tfidf_matrix).flatten()
        ranked = np.argsort(scores)[::-1]
        return [self._row(i, scores[i]) for i in ranked[:top_n] if scores[i] > 0]

    def search_knn(self, query, k=5):
        k = min(k, len(self.documents))
        qvec = self.vectorizer.transform([query])
        distances, indices = self.nn_model.kneighbors(qvec, n_neighbors=k)
        return [self._row(idx, 1 / (1 + dist))
                for dist, idx in zip(distances[0], indices[0])]

    def search_extended_boolean(self, query, top_n=20, p=2):
        analyzer = self.vectorizer.build_analyzer()
        terms = [t for t in analyzer(query) if t in self.vocab_index]
        if not terms:
            return []

        term_idx = [self.vocab_index[t] for t in terms]
        mat = self.tfidf_matrix.toarray()
        n = len(terms)

        scores = []
        for doc_i in range(len(self.documents)):
            vec = np.array([1 if mat[doc_i][ti] > 0 else 0 for ti in term_idx])
            score = 1 - ((np.sum((1 - vec) ** p) / n) ** (1 / p))
            scores.append((doc_i, score))

        scores.sort(key=lambda x: x[1], reverse=True)
        return [self._row(i, s) for i, s in scores[:top_n] if s > 0]
