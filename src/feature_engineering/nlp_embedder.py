"""
Synopsis NLP Intelligence & Semantic Embedder
Uses SentenceTransformer ('all-MiniLM-L6-v2') to produce 384-dimensional dense embeddings,
reduces to 16 components via PCA for tabular tree models (LightGBM/XGBoost),
preserves full 384-D embeddings for the PyTorch Deep Fusion network,
and extracts sentiment, story archetypes, and audience categories.
"""

from pathlib import Path
import re
import hashlib
from typing import Dict, Any, List, Optional, Tuple, Union
import numpy as np
import pandas as pd

try:
    import joblib
except ImportError:
    joblib = None

try:
    from sklearn.decomposition import PCA
except ImportError:
    PCA = None

try:
    from sentence_transformers import SentenceTransformer
except ImportError:
    SentenceTransformer = None

from config.settings import SAVED_MODELS_DIR

ARCHETYPE_PROTOTYPES = {
    "Hero Journey / Epic": "An epic hero embarks on a dangerous quest across worlds to defeat evil and save humanity.",
    "Heist / Crime": "A charismatic criminal masterminds a high stakes robbery with a crew of specialists against ruthless enemies.",
    "Dark Thriller / Mystery": "A detective unravels a chilling conspiracy and dark psychological secrets with deadly consequences.",
    "Romance / Relationship": "Two passionate souls fall deeply in love but face heartbreaking social obstacles and emotional trials.",
    "Underdog Triumph": "An unlikely protagonist rises from poverty and defeat through sheer grit to achieve legendary victory.",
    "Family / Comedy": "A hilarious and heartwarming family adventure filled with laughter, wacky mishaps, and wholesome love."
}

POSITIVE_WORDS = {
    "love", "triumph", "save", "hero", "victory", "magic", "wonder", "joy",
    "peace", "friendship", "family", "legendary", "brave", "hope", "inspire"
}
NEGATIVE_WORDS = {
    "death", "murder", "kill", "evil", "terror", "destroy", "dark", "fear",
    "deadly", "danger", "revenge", "betrayal", "sinister", "curse", "tragic"
}


class SynopsisNLPEmbedder:
    """NLP analysis and sentence embedding engine."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model_name = model_name
        self._text_model: Optional[Any] = None
        self.pca: Optional[Any] = None
        self.pca_path = SAVED_MODELS_DIR / "synopsis_pca.joblib"
        self._archetype_embeddings: Optional[Dict[str, np.ndarray]] = None
        self._synopsis_cache: Dict[str, Dict[str, Any]] = {}

    @property
    def text_model(self) -> Optional[Any]:
        if SentenceTransformer is None:
            return None
        if self._text_model is None:
            self._text_model = SentenceTransformer(self.model_name)
        return self._text_model

    def _ensure_archetypes(self):
        if self._archetype_embeddings is None:
            self._archetype_embeddings = {}
            for name, desc in ARCHETYPE_PROTOTYPES.items():
                emb = self.text_model.encode(desc, convert_to_numpy=True)
                norm = np.linalg.norm(emb)
                self._archetype_embeddings[name] = emb / max(norm, 1e-9)

    def extract_sentiment_and_text_stats(self, text: Optional[str]) -> Tuple[int, int, float, float]:
        """Calculates char count, word count, polarity sentiment, and subjectivity."""
        if not text or pd.isna(text):
            return 0, 0, 0.0, 0.5
            
        clean_text = str(text).strip()
        char_len = len(clean_text)
        words = re.findall(r'\b\w+\b', clean_text.lower())
        word_count = len(words)
        
        if word_count == 0:
            return char_len, 0, 0.0, 0.5
            
        pos_hits = sum(1 for w in words if w in POSITIVE_WORDS)
        neg_hits = sum(1 for w in words if w in NEGATIVE_WORDS)
        sentiment_polarity = (pos_hits - neg_hits) / max(pos_hits + neg_hits, 1)
        subjectivity = min(1.0, (pos_hits + neg_hits) / max(word_count * 0.1, 1.0))
        
        return char_len, word_count, round(sentiment_polarity, 3), round(subjectivity, 3)

    def classify_story_archetype(self, embedding_384: np.ndarray) -> Tuple[str, float]:
        """Classifies narrative archetype via cosine similarity against archetype prototypes."""
        self._ensure_archetypes()
        norm_emb = embedding_384 / max(np.linalg.norm(embedding_384), 1e-9)
        best_archetype = "General Narrative"
        best_sim = -1.0
        
        for name, arch_emb in self._archetype_embeddings.items():
            sim = float(np.dot(norm_emb, arch_emb))
            if sim > best_sim:
                best_sim = sim
                best_archetype = name
                
        return best_archetype, round(best_sim, 3)

    def fit_pca(self, synopsis_list: List[str], n_components: int = 16) -> PCA:
        """Fits PCA on synopsis embeddings from the training split."""
        valid_texts = [str(t) if pd.notnull(t) and len(str(t).strip()) > 5 else "Movie story" for t in synopsis_list]
        print(f"Computing embeddings for {len(valid_texts)} synopses to fit PCA({n_components})...")
        embeddings = self.text_model.encode(valid_texts, batch_size=64, show_progress_bar=False, convert_to_numpy=True)
        
        self.pca = PCA(n_components=n_components, random_state=42)
        self.pca.fit(embeddings)
        joblib.dump(self.pca, self.pca_path)
        print(f"Saved PCA transformer to {self.pca_path} (variance explained: {self.pca.explained_variance_ratio_.sum():.3f})")
        return self.pca

    def load_pca(self) -> Optional[Any]:
        """Loads fitted PCA transformer from disk."""
        if joblib is not None and self.pca_path.exists():
            self.pca = joblib.load(self.pca_path)
            return self.pca
        return None

    def transform_synopsis(self, synopsis: Optional[str]) -> Dict[str, Any]:
        """
        Transforms a synopsis into full NLP features:
        - 16 PCA components for tree models
        - Full 384-D vector for neural network
        - Sentiment polarity, subjectivity, char/word lengths
        - Archetype match and audience category
        """
        clean_text = str(synopsis).strip() if synopsis and pd.notnull(synopsis) else "Movie narrative."
        cache_key = hashlib.md5(clean_text.encode("utf-8")).hexdigest()
        if cache_key in self._synopsis_cache:
            return self._synopsis_cache[cache_key].copy()

        char_len, word_cnt, polarity, subj = self.extract_sentiment_and_text_stats(clean_text)

        if self.text_model is not None:
            emb_384 = self.text_model.encode(clean_text, convert_to_numpy=True)
            archetype, arch_sim = self.classify_story_archetype(emb_384)
        else:
            emb_384 = np.zeros(384, dtype=np.float32)
            archetype, arch_sim = "General Narrative", 0.0

        # Determine audience category
        if "Family" in archetype or "Comedy" in archetype:
            audience = "Family & Kids"
        elif "Dark" in archetype or "Heist" in archetype:
            audience = "Mature / Adult"
        elif "Hero" in archetype:
            audience = "Four-Quadrant Blockbuster"
        else:
            audience = "General Audience"

        if self.pca is None:
            self.load_pca()

        if self.pca is not None and self.text_model is not None:
            pca_16 = self.pca.transform(emb_384.reshape(1, -1))[0]
        else:
            # Fallback zero vector if PCA or SentenceTransformer is unavailable
            pca_16 = np.zeros(16, dtype=np.float32)

        result = {
            "synopsis_char_length": char_len,
            "synopsis_word_count": word_cnt,
            "synopsis_sentiment_score": polarity,
            "synopsis_subjectivity": subj,
            "synopsis_story_archetype": archetype,
            "synopsis_archetype_similarity": arch_sim,
            "synopsis_audience_target": audience,
            "embedding_384": emb_384
        }
        for i, val in enumerate(pca_16):
            result[f"synopsis_pca_{i+1}"] = round(float(val), 4)

        self._synopsis_cache[cache_key] = result
        return result
