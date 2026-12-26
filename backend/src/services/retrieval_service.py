import json
import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from src.models.document import Document, DocumentChunk
from src.services.embedding_service import embedding_service

STOPWORDS = {
    "the", "is", "are", "was", "were", "a", "an", "and", "or", "to", "for", "of",
    "in", "on", "at", "by", "with", "about", "as", "from", "can", "could", "would",
    "should", "do", "does", "did", "i", "my", "me", "we", "our", "you", "your", "how",
    "what", "when", "where", "which", "who", "many", "much", "get", "have", "has",
    "tell", "please", "explain", "there", "this", "that", "it", "be", "will", "if",
}


def _normalize_token(tok: str) -> str:
    if len(tok) > 4 and tok.endswith("ies"):
        return tok[:-3] + "y"
    if len(tok) > 3 and tok.endswith("es") and tok[-3] in {"s", "x", "z", "h"}:
        return tok[:-2]
    if len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
        return tok[:-1]
    return tok


class KnowledgeBaseRetriever:
    """Hybrid semantic retriever combining dense vector embeddings + TF-IDF + lexical overlap.

    Dense vectors are stored directly in SQLite (`document_chunks.embedding_json`) and computed
    via IBM watsonx.ai Slate embeddings when configured, or local TF-IDF + LSA (TruncatedSVD)
    by default.
    """

    def _compute_dense_scores(self, query: str, chunks: list[DocumentChunk]) -> np.ndarray:
        n = len(chunks)
        scores = np.zeros(n, dtype=float)
        if not chunks:
            return scores

        status = embedding_service.get_status()
        query_vec = None

        if status["provider"] == "watsonx_ai":
            try:
                vecs = embedding_service.embed_with_watsonx([query])
                if vecs:
                    query_vec = np.array(vecs[0], dtype=float)
            except Exception:
                query_vec = None

        if query_vec is None:
            embedding_service.rebuild_local_vectors(force=False)
            query_vec = embedding_service.embed_query_local(query)

        if query_vec is None or query_vec.size == 0:
            return scores

        q_norm = np.linalg.norm(query_vec)
        if q_norm == 0:
            return scores

        for idx, chunk in enumerate(chunks):
            if not chunk.embedding_json:
                continue
            try:
                c_vec = np.array(json.loads(chunk.embedding_json), dtype=float)
                if c_vec.shape != query_vec.shape:
                    continue
                c_norm = np.linalg.norm(c_vec)
                if c_norm > 0:
                    cos = float(np.dot(query_vec, c_vec) / (q_norm * c_norm))
                    scores[idx] = max(0.0, cos)
            except (ValueError, TypeError):
                continue
        return scores

    def retrieve(self, query: str, top_k: int = 4, category: str | None = None) -> list[dict]:
        cleaned_query = (query or "").strip()
        if not cleaned_query:
            return []

        query_obj = DocumentChunk.query.join(Document).order_by(DocumentChunk.id.asc())
        if category and category.lower() != "all":
            query_obj = query_obj.filter(Document.category == category)

        chunks = query_obj.all()
        if not chunks:
            return []

        corpus = [
            f"{c.document.filename} {c.document.category} {c.content}"
            for c in chunks
        ]

        # 1. Exact TF-IDF cosine score
        try:
            vectorizer = TfidfVectorizer(
                ngram_range=(1, 2),
                stop_words="english",
                sublinear_tf=True,
                max_features=12000,
            )
            tfidf_matrix = vectorizer.fit_transform(corpus)
            query_vec = vectorizer.transform([cleaned_query])
            tfidf_scores = cosine_similarity(query_vec, tfidf_matrix).flatten()
        except ValueError:
            tfidf_scores = np.zeros(len(chunks))

        # 2. Dense semantic vector similarity score (from stored SQLite embeddings)
        dense_scores = self._compute_dense_scores(cleaned_query, chunks)

        # 3. Lexical overlap boost for precise HR policy terms (with simple plural normalization)
        q_tokens = {
            _normalize_token(tok)
            for tok in re.findall(r"[a-z0-9]+", cleaned_query.lower())
            if len(tok) > 2 and tok not in STOPWORDS
        }

        ranked: list[dict] = []
        for idx, chunk in enumerate(chunks):
            c_tokens = {
                _normalize_token(tok)
                for tok in re.findall(r"[a-z0-9]+", corpus[idx].lower())
                if len(tok) > 2
            }
            overlap_ratio = (len(q_tokens & c_tokens) / len(q_tokens)) if q_tokens else 0.0
            lexical_score = float(tfidf_scores[idx])
            semantic_score = float(dense_scores[idx])

            # Avoid boosting purely abstract LSA noise when query has zero real keyword match
            if lexical_score < 0.05 and overlap_ratio < 0.25:
                combined_score = lexical_score * 0.6 + semantic_score * 0.12
            else:
                # Normalized weights (0.65 + 0.35 = 1.0) plus overlap boost for exact HR keywords
                combined_score = (
                    (0.65 * lexical_score)
                    + (0.35 * semantic_score)
                    + (0.18 * overlap_ratio if overlap_ratio >= 0.33 else 0.0)
                )
            combined_score = min(1.0, combined_score)

            if combined_score > 0.09:
                ranked.append(
                    {
                        "chunk_id": chunk.id,
                        "document_id": chunk.document_id,
                        "filename": chunk.document.filename,
                        "category": chunk.document.category,
                        "is_demo": bool(chunk.document.is_demo),
                        "chunk_index": chunk.chunk_index,
                        "content": chunk.content,
                        "score": round(combined_score, 4),
                        "lexical_score": round(lexical_score, 4),
                        "semantic_score": round(semantic_score, 4),
                    }
                )

        ranked.sort(key=lambda item: item["score"], reverse=True)
        return ranked[:top_k]


retriever = KnowledgeBaseRetriever()
