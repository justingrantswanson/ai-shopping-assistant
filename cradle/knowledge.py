"""Care evidence with explicit provenance; shared sentence-window retrieval method."""
import re
from pathlib import Path
from navigator.config import Config
from navigator.retrieval import split_sentences

ROOT = Path(__file__).resolve().parents[1]


def guides(uploaded=()):
    return [
        {"id": "A06", "title": "Reading a garment care label", "kind": "Original prototype guide, reused from Shopping Assistant 1.0",
         "url": "https://github.com/justingrantswanson/ai-shopping-assistant/blob/main/data/content/a06.md",
         "text": (ROOT / "data/content/a06.md").read_text()},
        {"id": "C01", "title": "Confirming a garment record", "kind": "Cradle application policy", "url": "",
         "text": "A photo can show visible characteristics and readable label text. It cannot establish a garment’s age, remaining lifespan, exact fiber composition from appearance, or hidden damage. Ask the owner to confirm extracted fields. An unreadable or missing label remains unknown. A condition description is a dated observation, not a durability score. Cleaning recency comes only from explicitly recorded cleaning. Demo appointments do not establish that cleaning occurred. Never infer that a garment needs cleaning simply because a calendar interval has elapsed."},
        {"id": "C02", "title": "Keeping a useful care history", "kind": "Cradle application policy", "url": "",
         "text": "Record a cleaning, repair, or condition check only when the owner confirms it occurred. Keep dates and the source of each observation. A reminder is a request to check the garment, not proof that cleaning is due. Repair or stain treatment should be discussed with a qualified care professional when the label is unclear. Compare dated notes and photos without claiming that an unobserved issue improved. Simulated cleaning-provider events are examples and are excluded from actual care-event counts."},
        {"id": "W01", "title": "Wool care: check the garment’s instructions", "kind": "Short paraphrase of Woolmark guidance; not garment-specific certification",
         "url": "https://www.woolmark.com/care/how-to-wash-wool/",
         "text": "Check the sewn-in care label before choosing how to wash a wool garment. Machine washing is appropriate only where the garment’s care instructions permit it. A wool fiber description alone does not establish the allowed washing method."},
        {"id": "W02", "title": "Choosing detergent for washable wool", "kind": "Short paraphrase of Woolmark guidance",
         "url": "https://www.woolmark.com/care/best-detergent-when-washing-wool/",
         "text": "For wool garments that permit washing, Woolmark recommends a neutral, mild detergent, preferably one recommended for wool. Check both the garment label and detergent instructions. This guidance does not override a dry-clean-only label or certify a particular supply product."},
        *[{"id": g["id"], "title": g["title"], "text": g["text"], "url": "", "kind": "User-uploaded guide; unverified"} for g in uploaded],
    ]


def label_source(garment):
    if not garment:
        return []
    return [{"id": "LABEL", "title": garment["name"] + " — recorded label",
             "kind": "Synthetic example label" if garment["synthetic"] else "User-confirmed label" if garment["label_confirmed"] else "Unconfirmed label transcription",
             "url": "", "text": garment["label_text"] or "No care label recorded. Ask for a label photo or manual transcription.",
             "confirmed": garment["label_confirmed"]}]


class CareRetriever:
    """Same BGE/LlamaIndex/sentence-window pattern as the existing assistants.

    A shared base index contains only care guides. Uploaded guide windows are
    ranked lexically, separately labeled, and never persisted on the server.
    """
    def __init__(self, config=None):
        self.config = config or Config()
        self.index = None

    def prepare(self):
        if self.index is not None:
            return
        import torch
        from llama_index.core import VectorStoreIndex, Document
        from llama_index.core.node_parser import SentenceWindowNodeParser
        from llama_index.embeddings.huggingface import HuggingFaceEmbedding
        torch.set_num_threads(2)
        self.embedding = HuggingFaceEmbedding(model_name=self.config.embedding_model,
            revision=self.config.embedding_revision, device="cpu", normalize=True,
            trust_remote_code=False, max_length=512)
        docs = [Document(text=g["text"], id_=g["id"], metadata={"guide_id": g["id"]}) for g in guides()]
        parser = SentenceWindowNodeParser.from_defaults(window_size=2, sentence_splitter=split_sentences,
            window_metadata_key="window", original_text_metadata_key="original_text")
        nodes = parser.get_nodes_from_documents(docs)
        for node in nodes:
            node.excluded_embed_metadata_keys = list(node.metadata)
        self.index = VectorStoreIndex(nodes, embed_model=self.embedding)

    def retrieve(self, query, garment=None, uploaded=()):
        self.prepare()
        from llama_index.core.postprocessor import MetadataReplacementPostProcessor
        hits = self.index.as_retriever(similarity_top_k=4).retrieve(query[:1400])
        hits = [h.model_copy(deep=True) for h in hits]
        hits = MetadataReplacementPostProcessor(target_metadata_key="window").postprocess_nodes(hits)
        catalog = {g["id"]: g for g in guides()}
        results, seen = [], set()
        for hit in hits:
            gid = hit.node.metadata["guide_id"]
            if gid not in seen:
                seen.add(gid)
                results.append({**catalog[gid], "text": hit.node.text, "similarity": float(hit.score or 0)})
        # Small uploaded documents are searched locally without adding private data to a shared index.
        terms = set(re.findall(r"\w+", query.lower()))
        private = [g for g in guides(uploaded) if g["id"].startswith("U_")]
        ranked = sorted(private, key=lambda g: len(terms & set(re.findall(r"\w+", (g["title"]+" "+g["text"]).lower()))), reverse=True)
        private_hits = []
        for g in ranked[:2]:
            if terms & set(re.findall(r"\w+", (g["title"]+" "+g["text"]).lower())):
                private_hits.append({**g, "text": g["text"][:3500], "retrieval": "lexical overlap; user-uploaded"})
        return {"method": "BGE + LlamaIndex sentence windows (2 adjacent sentences); lexical search for uploads",
                "sources": label_source(garment) + results + private_hits}


class ReferenceRetriever:
    """Deterministic reference only for offline tests; never presented as a semantic run."""
    def retrieve(self, query, garment=None, uploaded=()):
        return {"method": "offline reference fixture", "sources": label_source(garment)+guides(uploaded)[:3]}
