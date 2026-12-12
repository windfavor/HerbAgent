import argparse
import hashlib
import json
from contextlib import closing
from pathlib import Path

import chromadb
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from .database import PROJECT_ROOT, SOURCE_COLUMNS, read_knowledge, source_ref

MODEL = "BAAI/bge-small-zh-v1.5"
EXPORT_REVISION = "75c43b069aac4d136ba6bc1122f995fedcfd2781"
MODEL_DIR = PROJECT_ROOT / ".herbagent" / "t04-input" / "bge"
INDEX_DIR = PROJECT_ROOT / ".herbagent" / "t04-index"
TOKENIZER_SHA = "48cea5d44424912a6fd1ea647bf4fe50b55ab8b1e5879c3275f80e339e8fae26"
MODEL_SHA = "b9837c19ce154ff0726d398ee77abbc03a7faf0476c6f93016c84e531be7ebb5"
MAX_TOKENS = 256
DIM = 512
PREFIX = "为这个句子生成表示以用于检索相关文章："


def sha256(text: bytes) -> str:
    return hashlib.sha256(text).hexdigest()


def local_asset(folder: Path, filename: str, expected: str) -> Path:
    path = folder / filename
    if sha256(path.read_bytes()) != expected:
        raise ValueError(f"Incorrect SHA-256 for {path}")
    return path


class BgeEncoder:
    def __init__(self, folder: Path):
        tokenizer_path = local_asset(folder, "tokenizer.json", TOKENIZER_SHA)
        model_path = local_asset(folder, "model_int8.onnx", MODEL_SHA)
        self.tokenizer = Tokenizer.from_file(str(tokenizer_path))
        self.tokenizer.enable_truncation(max_length=MAX_TOKENS)
        self.tokenizer.enable_padding(pad_id=self.tokenizer.token_to_id("[PAD]"), pad_token="[PAD]")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(str(model_path), options, providers=["CPUExecutionProvider"])

    def encode(self, texts: list[str], *, query: bool = False) -> np.ndarray:
        batch = self.tokenizer.encode_batch([PREFIX + text if query else text for text in texts])
        inputs = {
            "input_ids": np.asarray([row.ids for row in batch], dtype=np.int64),
            "attention_mask": np.asarray([row.attention_mask for row in batch], dtype=np.int64),
            "token_type_ids": np.asarray([row.type_ids for row in batch], dtype=np.int64),
        }
        vectors = self.session.run(["last_hidden_state"], inputs)[0][:, 0, :]
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        if vectors.shape != (len(texts), DIM) or vectors.dtype != np.float32 or not np.all(
            np.isfinite(norms) & (norms > 0)
        ):
            raise ValueError("Invalid embedding output")
        return vectors / norms


def load_corpus() -> tuple[str, dict]:
    with read_knowledge() as db:
        version = db.execute("SELECT graph_version FROM knowledge_snapshot").fetchone()[0]
        entities = {}
        for row in db.execute(
            """
            SELECT chunk_id, formula_id AS entity_id FROM formulas
            UNION SELECT chunk_id, herb_id FROM formula_items
            UNION SELECT chunk_id, herb_id FROM herb_origins
            UNION SELECT e.chunk_id, f.herb_id FROM fact_evidence e JOIN facts f USING (fact_id)
            ORDER BY chunk_id, entity_id
            """
        ):
            entities.setdefault(row["chunk_id"], []).append(row["entity_id"])
        rows = db.execute(
            f"""
            SELECT {SOURCE_COLUMNS}, c.excerpt, c.content_sha256
            FROM chunks c JOIN sources s USING (source_id)
            WHERE c.license_status = 'verified_for_display'
            ORDER BY c.chunk_id
            """
        )
        documents = {
            row["chunk_id"]: {
                **source_ref(row), "excerpt": row["excerpt"], "content_sha256": row["content_sha256"],
                "entity_ids": entities.get(row["chunk_id"], []),
            }
            for row in rows
        }
    for chunk in documents.values():
        if sha256(chunk["excerpt"].encode("utf-8")) != chunk["content_sha256"]:
            raise ValueError(f"Corpus hash mismatch for {chunk['chunk_id']}")
    return version, documents


def index_metadata(version: str, documents: dict) -> dict:
    signature = sha256(json.dumps(documents, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    corpus_version = f"{version}-{signature[:12]}"
    metadata = {
        "corpus_version": corpus_version, "corpus_sha256": signature,
        "embedding_model_id": MODEL, "export_revision": EXPORT_REVISION,
        "onnx_sha256": MODEL_SHA, "tokenizer_sha256": TOKENIZER_SHA,
        "dimension": DIM, "pooling": "CLS/l2", "max_tokens": MAX_TOKENS,
        "padding": "right/longest-in-batch",
        "query_prefix": PREFIX, "document_input": "locator_label + newline + excerpt",
    }
    index_version = sha256(json.dumps(metadata, sort_keys=True).encode("utf-8"))
    metadata["index_version"] = index_version
    return metadata


def search(query: str, limit: int, folder: Path, index_dir: Path, *, snapshot=None) -> dict:
    version, documents = snapshot if snapshot is not None else load_corpus()
    if not documents or not query.strip() or limit < 1:
        raise ValueError("A nonempty corpus, query and positive result limit are required")
    metadata = index_metadata(version, documents)
    index_version = metadata["index_version"]
    corpus_version = metadata["corpus_version"]
    encoder = BgeEncoder(folder)
    with closing(chromadb.PersistentClient(path=str(index_dir))) as client:
        collection = client.get_or_create_collection(
            name=f"herbagent-{index_version[:24]}", embedding_function=None,
            metadata=metadata, configuration={"hnsw": {"space": "cosine"}},
        )
        if collection.metadata != metadata:
            raise ValueError("Chroma model/corpus metadata mismatch")
        if collection.count() != len(documents):
            records = list(documents.values())
            for offset in range(0, len(records), 32):
                batch = records[offset:offset + 32]
                texts = [f"{c['locator']['label']}\n{c['excerpt']}" for c in batch]
                collection.upsert(
                    ids=[c["chunk_id"] for c in batch], embeddings=encoder.encode(texts).tolist(),
                    documents=texts,
                    metadatas=[
                        {"source_id": c["source_id"], "content_sha256": c["content_sha256"],
                         "corpus_version": corpus_version, "entity_ids": json.dumps(c["entity_ids"])}
                        for c in batch
                    ],
                )
        hits = collection.query(
            query_embeddings=encoder.encode([query], query=True).tolist(),
            n_results=min(limit, len(documents)), include=["distances", "metadatas"],
        )
        results = []
        for chunk_id, distance, stored in zip(hits["ids"][0], hits["distances"][0], hits["metadatas"][0]):
            chunk = documents[chunk_id]
            if stored["content_sha256"] != chunk["content_sha256"]:
                raise ValueError(f"Index hash mismatch for {chunk_id}")
            results.append({**chunk, "cosine_distance": round(distance, 6)})
        return {"query": query, "indexed_chunks": collection.count(), "index": metadata, "hits": results}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the T04 local BGE/Chroma retrieval pilot.")
    parser.add_argument("query")
    parser.add_argument("--top", default=5, type=int)
    parser.add_argument("--model-dir", default=MODEL_DIR, type=Path)
    parser.add_argument("--index-dir", default=INDEX_DIR, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = json.dumps(
        search(args.query, args.top, args.model_dir, args.index_dir), ensure_ascii=False, indent=2
    )
    if args.output:
        args.output.write_text(result + "\n", encoding="utf-8")
    else:
        print(result)


if __name__ == "__main__":
    main()
