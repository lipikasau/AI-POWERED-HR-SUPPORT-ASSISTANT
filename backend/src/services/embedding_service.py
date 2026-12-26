import json
import logging
import time
import numpy as np
import requests
from flask import current_app
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize
from src.database import db
from src.models.document import Document, DocumentChunk

logger = logging.getLogger(__name__)
IBM_IAM_TOKEN_URL = "https://iam.cloud.ibm.com/identity/token"


class EmbeddingService:
    """Computes dense semantic embeddings for HR policy chunks & queries.

    Supports two transparent modes:
      - `watsonx_ai`: Official IBM watsonx.ai /ml/v1/text/embeddings API
        (default model: ibm/slate-125m-english-rtrvr)
      - `local_hybrid`: Local normalized LSA dense vectors (TF-IDF + TruncatedSVD)
        stored directly in SQLite (`document_chunks.embedding_json`).
    """

    def __init__(self):
        self._cached_token: str | None = None
        self._token_expires_at: float = 0.0
        self._local_vectorizer: TfidfVectorizer | None = None
        self._local_svd: TruncatedSVD | None = None
        self._corpus_signature: tuple | None = None

    def get_status(self) -> dict:
        cfg = current_app.config
        requested = (cfg.get("EMBEDDING_PROVIDER") or "local_hybrid").strip().lower()
        wx_configured = bool(
            cfg.get("WATSONX_AI_API_KEY")
            and cfg.get("WATSONX_AI_URL")
            and cfg.get("WATSONX_AI_PROJECT_ID")
        )
        if requested == "watsonx_ai" and wx_configured:
            return {
                "provider": "watsonx_ai",
                "model": cfg.get("WATSONX_EMBEDDING_MODEL_ID", "ibm/slate-125m-english-rtrvr"),
                "is_mock": False,
                "label": f"IBM watsonx.ai Embeddings ({cfg.get('WATSONX_EMBEDDING_MODEL_ID')})",
                "vector_store": "SQLite Vector Store (embedding_json)",
            }
        return {
            "provider": "local_hybrid",
            "model": "tfidf-lsa-semantic-v1",
            "is_mock": True,
            "label": "Local Hybrid Semantic Embeddings (TF-IDF + LSA)",
            "vector_store": "SQLite Vector Store (embedding_json)",
            "note": (
                "Using local LSA dense embeddings stored in SQLite. "
                "Set EMBEDDING_PROVIDER=watsonx_ai with IBM credentials for Slate embeddings."
            ),
        }

    def _get_iam_token(self, api_key: str) -> str:
        now = time.time()
        if self._cached_token and now < self._token_expires_at:
            return self._cached_token
        resp = requests.post(
            IBM_IAM_TOKEN_URL,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "grant_type": "urn:ibm:params:oauth:grant-type:apikey",
                "apikey": api_key,
            },
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
        token = data["access_token"]
        expires_in = int(data.get("expires_in", 3600))
        self._cached_token = token
        self._token_expires_at = now + max(60, expires_in - 60)
        return token

    def embed_with_watsonx(self, texts: list[str]) -> list[list[float]]:
        cfg = current_app.config
        api_key = cfg.get("WATSONX_AI_API_KEY", "")
        base_url = cfg.get("WATSONX_AI_URL", "https://us-south.ml.cloud.ibm.com").rstrip("/")
        project_id = cfg.get("WATSONX_AI_PROJECT_ID", "")
        version = cfg.get("WATSONX_AI_VERSION", "2025-02-11")
        model_id = cfg.get("WATSONX_EMBEDDING_MODEL_ID", "ibm/slate-125m-english-rtrvr")

        if not (api_key and project_id):
            raise ValueError("IBM watsonx.ai embedding credentials are not configured.")

        token = self._get_iam_token(api_key)
        endpoint = f"{base_url}/ml/v1/text/embeddings?version={version}"
        resp = requests.post(
            endpoint,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json={
                "model_id": model_id,
                "project_id": project_id,
                "inputs": texts,
            },
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        return [item["embedding"] for item in data.get("results", [])]

    def rebuild_local_vectors(self, force: bool = False) -> int:
        """Fit TF-IDF + TruncatedSVD over all chunks and persist normalized vectors in SQLite."""
        chunks = DocumentChunk.query.join(Document).order_by(DocumentChunk.id.asc()).all()
        if not chunks:
            self._local_vectorizer = None
            self._local_svd = None
            self._corpus_signature = None
            return 0

        sig = (
            id(current_app._get_current_object()),
            tuple((c.id, hash(c.content)) for c in chunks),
        )
        if not force and self._corpus_signature == sig and all(c.embedding_json for c in chunks):
            return len(chunks)

        texts = [f"{c.document.filename} {c.document.category} {c.content}" for c in chunks]
        vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            stop_words="english",
            sublinear_tf=True,
            max_features=8000,
        )
        try:
            tfidf_matrix = vectorizer.fit_transform(texts)
        except ValueError:
            return 0

        n_samples, n_features = tfidf_matrix.shape
        n_components = min(32, max(2, min(n_samples, n_features) - 1))

        if n_samples >= 3 and n_features >= 3:
            svd = TruncatedSVD(n_components=n_components, random_state=42)
            dense = normalize(svd.fit_transform(tfidf_matrix))
            self._local_svd = svd
        else:
            dense = normalize(tfidf_matrix.toarray())
            self._local_svd = None

        self._local_vectorizer = vectorizer
        self._corpus_signature = sig

        for chunk, vec in zip(chunks, dense):
            chunk.embedding_json = json.dumps([round(float(x), 5) for x in vec.tolist()])
        db.session.commit()
        return len(chunks)

    def embed_query_local(self, query: str) -> np.ndarray | None:
        if not self._local_vectorizer:
            self.rebuild_local_vectors(force=False)
        if not self._local_vectorizer:
            return None
        vec = self._local_vectorizer.transform([query])
        if self._local_svd is not None:
            dense = normalize(self._local_svd.transform(vec))[0]
        else:
            dense = normalize(vec.toarray())[0]
        return dense

    def index_document_chunks(self, document_id: int) -> None:
        """Compute and persist embeddings for a newly uploaded document."""
        status = self.get_status()
        if status["provider"] == "watsonx_ai":
            chunks = (
                DocumentChunk.query.filter_by(document_id=document_id)
                .order_by(DocumentChunk.chunk_index.asc())
                .all()
            )
            if not chunks:
                return
            try:
                vectors = self.embed_with_watsonx([c.content for c in chunks])
                for chunk, vec in zip(chunks, vectors):
                    chunk.embedding_json = json.dumps(vec)
                db.session.commit()
                return
            except Exception as exc:
                logger.warning("watsonx.ai embedding failed, falling back to local LSA: %s", exc)

        self.rebuild_local_vectors(force=True)


embedding_service = EmbeddingService()
