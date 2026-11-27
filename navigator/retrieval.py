"""CPU BGE embeddings, persisted LlamaIndex indexes and sentence-window expansion."""
import hashlib
import json
import os
from pathlib import Path

from .catalog import build_catalog, dataset_version, read_csv
from .config import Config


def category_diverse_candidates(ranked, limit):
    """Category coverage within an already eligible, similarity-ranked pool.

    First take the highest-scoring member of each category, then fill remaining
    slots in similarity order. This is candidate selection, not relevance approval.
    """
    selected, ids, categories = [], set(), set()
    for row in ranked:
        if len(selected) >= limit:
            break
        if row['category'] not in categories and row['product_id'] not in ids:
            selected.append(row)
            ids.add(row['product_id'])
            categories.add(row['category'])
    for row in ranked:
        if len(selected) >= limit:
            break
        if row['product_id'] not in ids:
            selected.append(row)
            ids.add(row['product_id'])
    # Preserve similarity order in the selected subset.
    return [row for row in ranked if row['product_id'] in ids][:limit]


def split_sentences(text):
    """Use LlamaIndex's sentence boundaries without an unrelated corpus download.

    The pinned LlamaIndex version constructs PunktSentenceTokenizer() internally,
    but its global helper also loads stopwords. Our index never uses stopwords.
    Supplying the same tokenizer explicitly avoids that unnecessary dependency.
    """
    from nltk.tokenize import PunktSentenceTokenizer
    from llama_index.core.node_parser.text.utils import split_by_sentence_tokenizer_internal
    return split_by_sentence_tokenizer_internal(text, PunktSentenceTokenizer())


class Retrieval:
    def __init__(self, config: Config = Config(), embed_model=None, tokenizer=None):
        self.config = config
        if embed_model is None:
            os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
            from llama_index.embeddings.huggingface import HuggingFaceEmbedding
            from transformers import AutoTokenizer
            import torch
            torch.set_num_threads(max(1, min(4, os.cpu_count() or 1)))
            embed_model = HuggingFaceEmbedding(
                model_name=config.embedding_model, device="cpu", max_length=512,
                normalize=True, embed_batch_size=16, trust_remote_code=False,
                revision=config.embedding_revision,
            )
            tokenizer = AutoTokenizer.from_pretrained(config.embedding_model,
                revision=config.embedding_revision, trust_remote_code=False)
        self.embed_model = embed_model
        self.tokenizer = tokenizer
        self.version = dataset_version(config.root)
        self.sources = {s["article_id"]: s for s in read_csv(config.root / "data/sources.csv")}
        signature = json.dumps({"data": self.version, "model": config.embedding_model, "revision":config.embedding_revision,
            "chunk": config.chunk_size, "overlap": config.chunk_overlap,
            "window": config.window_size, "schema": 1}, sort_keys=True)
        self.index_path = config.cache / hashlib.sha256(signature.encode()).hexdigest()[:16]
        self.indexes = {}

    def count_tokens(self, text):
        if self.tokenizer is None:
            return len(text.split())
        return len(self.tokenizer.encode(text, add_special_tokens=True))

    def _tokenize(self, text):
        return self.tokenizer.encode(text, add_special_tokens=False) if self.tokenizer else text.split()

    def prepare(self):
        from llama_index.core import StorageContext, load_index_from_storage, VectorStoreIndex, SimpleDirectoryReader
        from llama_index.core.node_parser import SentenceSplitter, SentenceWindowNodeParser
        from llama_index.core.schema import TextNode

        self.config.cache.mkdir(parents=True, exist_ok=True)
        build_catalog(self.config.root, self.config.database)
        names = ("content_basic", "content_window", "products")
        if all((self.index_path / name / "index_store.json").exists() for name in names):
            self.indexes = {name: load_index_from_storage(
                StorageContext.from_defaults(persist_dir=str(self.index_path / name)), embed_model=self.embed_model
            ) for name in names}
            return self

        documents = []
        data_root = (self.config.root / "data").resolve()
        for source in self.sources.values():
            path = (data_root / source["path"]).resolve()
            if not path.is_relative_to(data_root):
                raise ValueError("Source path must be inside data/")
            # Reader permits Markdown, text or PDF replacements listed in sources.csv.
            docs = SimpleDirectoryReader(input_files=[str(path)]).load_data()
            for page, doc in enumerate(docs, start=1):
                doc.id_ = f"{source['article_id']}:page:{page}"
                doc.metadata = {"article_id":source["article_id"],"title":source["title"],
                    "source_kind":source["source_kind"],"page":page}
                doc.excluded_embed_metadata_keys = list(doc.metadata)
            documents.extend(docs)

        basic = SentenceSplitter(chunk_size=self.config.chunk_size, chunk_overlap=self.config.chunk_overlap,
            tokenizer=self._tokenize, chunking_tokenizer_fn=split_sentences,
            include_metadata=False).get_nodes_from_documents(documents)
        window = SentenceWindowNodeParser.from_defaults(window_size=self.config.window_size,
            sentence_splitter=split_sentences, window_metadata_key="window",
            original_text_metadata_key="original_text").get_nodes_from_documents(documents)
        # include_metadata=False avoids metadata consuming the chunk token budget; restore provenance.
        source_docs = {d.id_: d for d in documents}
        for node in basic:
            if node.ref_doc_id in source_docs:
                node.metadata.update(source_docs[node.ref_doc_id].metadata)
        products = []
        for row in read_csv(self.config.root / "data/products.csv"):
            text = f"{row['name']}. {row['description']} Material: {row['material']}. Color: {row['color']}. Category: {row['category']}. {row['tags']}"
            products.append(TextNode(id_=row["product_id"],text=text,metadata={"product_id":row["product_id"]}))

        for name, nodes in zip(names, (basic, window, products)):
            for number, node in enumerate(nodes):
                if name != "products":
                    node.id_ = f"{name}:{number:05}"
                # Index only primary text, never the expanded window, titles or IDs.
                node.excluded_embed_metadata_keys = list(node.metadata)
                node.excluded_llm_metadata_keys = list(node.metadata)
                if self.count_tokens(node.text) > 480:
                    raise ValueError(f"{node.id_} exceeds the BGE input allowance; split this source before indexing.")
            index = VectorStoreIndex(nodes, embed_model=self.embed_model, show_progress=False)
            index.storage_context.persist(persist_dir=str(self.index_path / name))
            self.indexes[name] = index
        return self

    def query_vector(self, text):
        if len(text) > self.config.max_query_chars or self.count_tokens(text) > 480:
            raise ValueError("Please shorten this request so its meaning fits the embedding model's input.")
        return self.embed_model.get_query_embedding(text)

    def content(self, query: str, method="basic") -> list[dict]:
        from llama_index.core.schema import QueryBundle
        from llama_index.core.postprocessor import MetadataReplacementPostProcessor
        if method not in {"basic", "window"}:
            raise ValueError("Choose basic or window retrieval")
        bundle = QueryBundle(query_str=query, embedding=self.query_vector(query))
        hits = self.indexes[f"content_{method}"].as_retriever(similarity_top_k=self.config.top_k).retrieve(bundle)
        # Copy nodes before context expansion so cached index text remains sentence-sized.
        hits = [h.model_copy(deep=True) for h in hits]
        if method == "window":
            hits = MetadataReplacementPostProcessor(target_metadata_key="window").postprocess_nodes(hits)
        output, seen, remaining = [], set(), self.config.evidence_chars
        for hit in hits:
            text = hit.node.text.strip()
            aid = hit.node.metadata.get("article_id")
            if not aid or (aid, text) in seen or remaining <= 0:
                continue
            # Suppress contained windows; preserve non-contained evidence and its provenance.
            if any(item["article_id"] == aid and text in item["text"] for item in output):
                continue
            seen.add((aid, text))
            clipped = text[:remaining]
            remaining -= len(clipped)
            output.append({"node_id":hit.node.node_id,"article_id":aid,
                "title":self.sources[aid]["title"],"text":clipped,
                "score":float(hit.score or 0),"context_truncated":len(clipped) < len(text),
                "matched_sentence":hit.node.metadata.get("original_text") if method == "window" else None})
        return output

    def products(self, query: str, eligible: list[dict], *, diversify=False) -> list[dict]:
        from llama_index.core.schema import QueryBundle
        from llama_index.core.indices.vector_store.retrievers import VectorIndexRetriever
        if not eligible:
            return []  # Empty allowlist must never fall through to unrestricted retrieval.
        by_id = {p["product_id"]:p for p in eligible}
        bundle = QueryBundle(query_str=query, embedding=self.query_vector(query))
        hits = VectorIndexRetriever(index=self.indexes["products"],
            similarity_top_k=min(self.config.product_pool_k if diversify else self.config.top_k, len(eligible)),
            node_ids=list(by_id)
        ).retrieve(bundle)
        ranked = [{**by_id[h.node.metadata["product_id"]], "score":float(h.score or 0),
                   "similarity_rank":rank}
            for rank,h in enumerate(hits,1) if h.node.metadata["product_id"] in by_id]
        return category_diverse_candidates(ranked,self.config.top_k) if diversify else ranked

