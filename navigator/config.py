from dataclasses import dataclass
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Config:
    root: Path = ROOT
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_revision: str = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
    chunk_size: int = 128
    chunk_overlap: int = 16
    window_size: int = 2
    top_k: int = 5
    product_pool_k: int = 60
    evidence_chars: int = 10000
    max_query_chars: int = 1500

    @property
    def cache(self):
        return self.root / ".cache" / "navigator"

    @property
    def database(self):
        return self.cache / "catalog.sqlite"

    @property
    def model_id(self):
        return os.getenv("OPENAI_MODEL", "gpt-6-luna").strip() or "gpt-6-luna"

    @property
    def api_key_configured(self):
        return bool(os.getenv("OPENAI_API_KEY", "").strip())

    @property
    def reasoning_effort(self):
        # Terra supports none; use it for the bounded interactive contracts.
        # Other model families retain low unless explicitly configured.
        default = "none" if self.model_id in {"gpt-6.1-terra", "gpt-6-luna"} else "low"
        return os.getenv("OPENAI_REASONING_EFFORT", "").strip() or default

    @property
    def judge_model_id(self):
        return os.getenv("OPENAI_JUDGE_MODEL", "").strip() or "gpt-6.1-terra"

