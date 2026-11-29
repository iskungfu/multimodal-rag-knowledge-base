"""Fixed-workload latency diagnosis. Uses isolated storage and read-only public vectors."""
from __future__ import annotations

import argparse
from collections.abc import Mapping
from contextlib import contextmanager
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import statistics
import sys
from time import perf_counter
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.acceptance_report import begin_report, finish_report

QUESTION = "依据《大作手回忆录》中利弗莫尔的交易方法，核对耐心等待、顺势而为和及时止损的依据。请引用已导入的公共知识原文。"
BOOK = ROOT / "temp_data/books/reminiscences-of-a-stock-operator-2026-11-29"


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def emit(value):
    print(json.dumps(value, ensure_ascii=False), flush=True)


def memory():
    import psutil
    return {"available_mb": round(psutil.virtual_memory().available / 2**20),
            "process_rss_mb": round(psutil.Process().memory_info().rss / 2**20)}


def summary(values):
    return {"n": len(values), "min": round(min(values), 4),
            "median": round(statistics.median(values), 4), "max": round(max(values), 4)}


class Timings:
    def __init__(self):
        self.events = []

    @contextmanager
    def span(self, name, **metadata):
        event = {"stage": name, **metadata}
        start = perf_counter()
        try:
            yield event
        except Exception as error:
            event["error_type"] = type(error).__name__
            raise
        finally:
            event["seconds"] = round(perf_counter() - start, 6)
            self.events.append(event)

    def wrap(self, name, function):
        def observed(*args, **kwargs):
            with self.span(name):
                return function(*args, **kwargs)
        return observed


def fixture(folder):
    from knowledge.processor.import_processor.nodes.document_split_node import DocumentSplitNode
    from knowledge.strategy.privacy import sanitize_markdown
    source = json.loads((folder / "source.json").read_text(encoding="utf-8"))
    book_path = folder / source["prepared_file"]
    text = book_path.read_text(encoding="utf-8")
    if hashlib.sha256(book_path.read_bytes()).hexdigest() != source["prepared_sha256"]:
        raise ValueError("book_hash_mismatch")
    verification = json.loads((folder / "verification.json").read_text(encoding="utf-8"))
    chunks = DocumentSplitNode().process({"md_content": sanitize_markdown(text),
              "file_title": source["title"], "owner_id": "public"})["chunks"]
    indexes = [round(i * (len(chunks) - 1) / 7) for i in range(8)]
    item_name = verification["item_names"][0]
    texts = [item_name + "\n" + chunks[i]["text"] for i in indexes]
    return {"question": QUESTION, "prepared_sha256": source["prepared_sha256"],
            "chunk_indexes": indexes, "texts": texts, "text_sha256": [digest(t) for t in texts],
            "book_chunk_ids": verification["chunk_ids"]}


def query_probe(args, report, fixed):
    from unittest.mock import patch
    from openai.resources.chat.completions import Completions
    from fastapi.testclient import TestClient
    from knowledge.api.query_api import create_app
    from knowledge.runtime import QueryRuntime, RuntimeConfig
    from knowledge.utils.clients.ai_clients import AIClients
    from knowledge.utils.embedding_util import generate_bge_m3_hybrid_vectors
    from knowledge.investment.generation import evidence_text

    runtime = QueryRuntime(RuntimeConfig.acceptance("stock", "latency_" + uuid4().hex, shared_public=True))
    timer = Timings()
    report["scope"] = "isolated actual HTTP API; borrowed public vectors; empty personal/review/settings"
    report["runs"] = []
    expected = (json.loads(args.expected_fixture.read_text(encoding="utf-8"))
                if args.expected_fixture else None)
    selected_documents = []
    try:
        with timer.span("embedding_model_load"):
            embedder = AIClients.get_bge_m3_client()
        with timer.span("reranker_model_load"):
            reranker = AIClients.get_bge_m3_rerank_client()
        with timer.span("local_model_warmup"):
            generate_bge_m3_hybrid_vectors(embedder, [QUESTION])
            reranker.compute_score([(QUESTION, fixed["texts"][0])])
        report["setup"] = list(timer.events)
        emit({"setup": report["setup"], "memory": memory()})

        assistant = runtime.investment
        assistant.retriever.embed = timer.wrap("query_embedding", assistant.retriever.embed)
        original_search = assistant.retriever.search
        def search(kind, *values, **options):
            with timer.span("search_" + kind) as event:
                result = original_search(kind, *values, **options)
                event["count"] = len(result)
                event["content_sha256"] = [digest(v["content"]) for v in result]
                return result
        assistant.retriever.search = search
        original_rerank = assistant.reranker
        def rerank(query, documents):
            snapshot = {"query": query, "documents": documents}
            snapshot_path = args.output / "rerank-fixture.json"
            if not snapshot_path.exists():
                snapshot_path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
            with timer.span("rerank", candidates=len(documents),
                            input_sha256=digest(json.dumps(snapshot, ensure_ascii=False, sort_keys=True))) as event:
                event["same_expected_candidates"] = snapshot == expected if expected else None
                result = original_rerank(query, documents)
                event["ranked_ids"] = [item["chunk_id"] for item in result[0]]
                event["scores"] = [item["score"] for item in result[0]]
                return result
        assistant.reranker = rerank
        assistant.selector.bind_sources = timer.wrap("selection_bind", assistant.selector.bind_sources)
        assistant.selector.select = timer.wrap("selection_total", assistant.selector.select)
        original_answer = assistant.answer
        def answer(*values, **options):
            with timer.span("investment_graph") as event:
                result = original_answer(*values, **options)
                selected_documents[:] = result["reranked_docs"]
                event.update(rerank_status=result["rerank_status"], selection_status=result["selection_status"],
                             selection_error=result["selection_error"],
                             routes={k: v["status"] for k, v in result["routes"].items()},
                             selected_ids=[d["chunk_id"] for d in result["reranked_docs"]])
                return result
        assistant.answer = answer
        original_completion = Completions.create
        def completion(client, *values, **options):
            with timer.span("llm_request") as event:
                response = original_completion(client, *values, **options)
                if response.usage:
                    event["usage"] = response.usage.model_dump()
                event["finish_reason"] = response.choices[0].finish_reason
                return response

        app = create_app(summary_enabled=False, runtime=runtime)
        with patch.object(Completions, "create", completion), TestClient(app) as api:
            for index in range(args.repeats):
                timer.events.clear()
                before = memory()
                start = perf_counter()
                response = api.post("/query", json={"query": QUESTION, "is_stream": False,
                                    "session_id": "latency-" + uuid4().hex})
                elapsed = perf_counter() - start
                response.raise_for_status()
                body = response.json()
                graph = next((e for e in timer.events if e["stage"] == "investment_graph"), {})
                ranked = next((e for e in timer.events if e["stage"] == "rerank"), {})
                selected_ids = graph.get("selected_ids", [])
                rendered = body.get("answer", "")
                quality = {
                    "same_candidates": ranked.get("same_expected_candidates") if expected else True,
                    "same_selected_ids": selected_ids == args.expected_ids if args.expected_ids else True,
                    "rendered_citations_match": re.findall(r"\[chunk_id=([^\]]+)\]", rendered) == selected_ids,
                    "complete_source_text": bool(selected_documents) and all(
                        evidence_text(item["content"]) in rendered for item in selected_documents),
                    "public_only": bool(selected_documents) and all(
                        item["source"] == "knowledge" and item["owner_id"] == "public"
                        and item["collection"] in runtime.config.borrowed_vectors for item in selected_documents),
                    "empty_personal_and_review": all(graph.get("routes", {}).get(kind) == "empty"
                                                     for kind in ("personal", "review")),
                }
                valid = (not body.get("error") and graph.get("selection_status") == "completed"
                         and graph.get("rerank_status") == "completed"
                         and bool(set(selected_ids) & set(fixed["book_chunk_ids"]))
                         and all(quality.values()))
                run = {"iteration": index + 1, "seconds": round(elapsed, 6), "valid": valid,
                       "quality": quality,
                       "memory_before": before, "memory_after": memory(), "events": list(timer.events)}
                report["runs"].append(run)
                emit(run)
                (args.output / "partial.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        report["latency_seconds"] = summary([r["seconds"] for r in report["runs"]])
        stages = {e["stage"] for r in report["runs"] for e in r["events"]}
        report["stage_seconds"] = {stage: summary([sum(e["seconds"] for e in r["events"] if e["stage"] == stage)
                                                  for r in report["runs"]]) for stage in sorted(stages)}
        report["all_valid"] = all(r["valid"] for r in report["runs"])
        report["within_diagnostic_budget"] = all(r["seconds"] <= args.budget_seconds for r in report["runs"])
        report["passed"] = report["all_valid"] and report["within_diagnostic_budget"]
    finally:
        report["cleanup"] = runtime.close()
        if not all(report["cleanup"].values()):
            report["passed"] = False


class ForwardProbe:
    """Process-local experiment: reuse only an immediately repeated first forward.

    This is diagnostic instrumentation, not a production cache or library patch.
    Input hashes include all tensors and non-tensor options; each encode call gets
    a fresh probe. CPU only, since a GPU timer would require synchronization.
    """
    def __init__(self, module, reuse=False):
        self.module, self.reuse = module, reuse
        self.events = []
        self.previous_key = None
        self.previous_output = None

    def __enter__(self):
        from unittest.mock import patch
        import torch
        original = self.module.forward

        def fingerprint(value, target):
            if torch.is_tensor(value):
                if value.device.type != "cpu":
                    raise ValueError("forward_probe_requires_cpu")
                target.update(str((str(value.dtype), tuple(value.shape))).encode())
                target.update(value.detach().numpy().tobytes())
            elif isinstance(value, Mapping):
                for key in sorted(value):
                    target.update(key.encode())
                    fingerprint(value[key], target)
            elif isinstance(value, (list, tuple)):
                for item in value:
                    fingerprint(item, target)
            else:
                target.update(repr(value).encode())

        def forward(*values, **options):
            key = hashlib.sha256()
            probe_start = perf_counter()
            fingerprint((values, options), key)
            encoded = key.hexdigest()
            hashing_seconds = perf_counter() - probe_start
            reused = self.reuse and len(self.events) == 1 and encoded == self.previous_key
            start = perf_counter()
            output = self.previous_output if reused else original(*values, **options)
            elapsed = perf_counter() - start
            inputs = values[0] if values and isinstance(values[0], Mapping) else options
            shape = list(inputs["input_ids"].shape) if "input_ids" in inputs else None
            self.events.append({"input_sha256": encoded, "input_shape": shape,
                                "seconds": elapsed, "hash_seconds": hashing_seconds, "reused": reused})
            self.previous_key, self.previous_output = encoded, output
            return output
        self.patch = patch.object(self.module, "forward", forward)
        self.patch.__enter__()
        return self

    def __exit__(self, *exc):
        self.patch.__exit__(*exc)
        self.previous_output = None


def compare_vectors(actual, expected):
    import numpy as np
    a, b = np.asarray(actual["dense"]), np.asarray(expected["dense"])
    dense_error = float(np.max(np.abs(a - b)))
    sparse_error, same_keys = 0.0, True
    for left, right in zip(actual["sparse"], expected["sparse"]):
        same_keys = same_keys and left.keys() == right.keys()
        sparse_error = max(sparse_error, max((abs(left.get(k, 0) - right.get(k, 0))
                                             for k in left.keys() | right.keys()), default=0.0))
    return {"equivalent": (a.shape == b.shape and len(actual["sparse"]) == len(expected["sparse"])
                           and same_keys and dense_error <= 1e-6 and sparse_error <= 1e-6),
            "max_dense_error": dense_error, "max_sparse_error": sparse_error, "same_sparse_keys": same_keys}


def forward_probe(args, report, fixed):
    import inspect
    import numpy as np
    from knowledge.utils.clients.ai_clients import AIClients
    from knowledge.utils.embedding_util import generate_bge_m3_hybrid_vectors
    from knowledge.processor.import_processor.nodes.bge_embedding_chunks_node import BgeEmbeddingChunksNode
    from knowledge.investment.generation import rerank as application_rerank

    # Keep the original diagnostic experiment independent of the production fix.
    os.environ["BGE_REUSE_CPU_PROBE"] = "0"

    timer = Timings()
    if args.mode == "embedding":
        with timer.span("embedding_model_load"):
            client = AIClients.get_bge_m3_client()
        module = client.model.model
        implementation = client.model.encode_single_device
        node = BgeEmbeddingChunksNode()
        # Actual import node call site, without import DB writes or file backups.
        chunks = [{"item_name": text.split("\n", 1)[0], "text": text.split("\n", 1)[1]} for text in fixed["texts"]]
        def encode_book():
            result = node._embedding_chunks([dict(chunk) for chunk in chunks])
            return {"dense": [v["dense_vector"] for v in result], "sparse": [v["sparse_vector"] for v in result]}
        workloads = {"book_8_chunks": encode_book,
                     "query_1": lambda: generate_bge_m3_hybrid_vectors(client, [QUESTION])}
        with timer.span("warmup"):
            generate_bge_m3_hybrid_vectors(client, [QUESTION])
        tokenizer = client.model.tokenizer
        token_counts = [len(tokenizer.encode(t, truncation=False)) for t in fixed["texts"]]
        report["tokenization"] = {"untruncated_lengths": token_counts,
            "configured_max_length": client.model.passage_max_length,
            "truncated_samples": sum(n > client.model.passage_max_length for n in token_counts)}
    else:
        if args.rerank_fixture is None:
            raise ValueError("rerank_fixture_required")
        captured = json.loads(args.rerank_fixture.read_text(encoding="utf-8"))
        report["rerank_fixture_sha256"] = hashlib.sha256(args.rerank_fixture.read_bytes()).hexdigest()
        with timer.span("reranker_model_load"):
            client = AIClients.get_bge_m3_rerank_client()
        module = client.model
        implementation = client.compute_score_single_gpu if hasattr(client, "compute_score_single_gpu") else client.compute_score_single_device
        documents = captured["documents"]
        query = captured["query"]
        def rank_documents():
            result, status = application_rerank(query, documents)
            if status != "completed":
                raise RuntimeError("rerank_not_completed")
            return {"ids": [v["chunk_id"] for v in result], "scores": [v["score"] for v in result]}
        workloads = {"rerank_" + str(len(documents)): rank_documents}
        with timer.span("warmup"):
            client.compute_score([(query, documents[0]["content"])])
    source_path = Path(inspect.getsourcefile(inspect.unwrap(implementation)))
    report["installed_implementation"] = {"path": str(source_path),
                                         "sha256": hashlib.sha256(source_path.read_bytes()).hexdigest()}
    report["setup"] = timer.events
    report["scope"] = "CPU process-local A/B; no storage or LLM calls; production behavior unchanged"
    report["workloads"] = {}
    for name, invoke in workloads.items():
        measurements = []
        reference = None
        for iteration in range(args.repeats):
            # Alternate A/B order to reduce temperature and order bias.
            for reuse in ([False, True] if iteration % 2 == 0 else [True, False]):
                before = memory()
                with ForwardProbe(module, reuse=reuse) as probe:
                    start = perf_counter()
                    value = invoke()
                    elapsed = perf_counter() - start
                if reference is None:
                    reference = value
                if args.mode == "embedding":
                    comparison = compare_vectors(value, reference)
                else:
                    comparison = {"equivalent": value["ids"] == reference["ids"] and bool(np.allclose(
                        value["scores"], reference["scores"], rtol=0, atol=1e-6)),
                        "same_ordered_ids": value["ids"] == reference["ids"],
                        "max_score_error": float(np.max(np.abs(np.asarray(value["scores"]) - np.asarray(reference["scores"]))))}
                record = {"iteration": iteration + 1, "reuse_probe_output": reuse, "seconds": elapsed,
                          "forward_events": probe.events, "memory_before": before, "memory_after": memory(),
                          **comparison}
                measurements.append(record)
                emit({"workload": name, **record})
        baseline = [r for r in measurements if not r["reuse_probe_output"]]
        experiment = [r for r in measurements if r["reuse_probe_output"]]
        duplicate_fraction = [r["forward_events"][1]["seconds"] / r["seconds"] for r in baseline
                              if len(r["forward_events"]) == 2 and
                              r["forward_events"][0]["input_sha256"] == r["forward_events"][1]["input_sha256"]]
        report["workloads"][name] = {"measurements": measurements,
            "baseline_seconds": summary([r["seconds"] for r in baseline]),
            "reuse_seconds": summary([r["seconds"] for r in experiment]),
            "duplicate_forward_fraction": summary(duplicate_fraction) if duplicate_fraction else None,
            "all_equivalent": all(r["equivalent"] for r in measurements)}
        (args.output / "partial.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    report["passed"] = all(w["all_equivalent"] for w in report["workloads"].values())
    report["duplicate_compute_reproduced"] = any(w["duplicate_forward_fraction"] for w in report["workloads"].values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New evidence directory")
    parser.add_argument("--book", type=Path, default=BOOK)
    parser.add_argument("--mode", choices=("query", "embedding", "rerank"), default="query")
    parser.add_argument("--rerank-fixture", type=Path)
    parser.add_argument("--expected-fixture", type=Path)
    parser.add_argument("--expected-ids", nargs="*")
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--budget-seconds", type=float, default=15)
    args = parser.parse_args()
    if args.repeats < 1 or args.output.exists():
        parser.error("repeats must be positive; output must not exist")
    args.output.mkdir(parents=True)
    (args.output / "harness.py").write_bytes(Path(__file__).read_bytes())
    logging.disable(logging.CRITICAL)
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_PROGRESS_BARS="1",
                      TOKENIZERS_PARALLELISM="false")
    from dotenv import load_dotenv
    load_dotenv(ROOT / "knowledge/.env")
    os.environ.setdefault("AFK_TEST_DB_NAME", "latency_diagnostics")
    report = begin_report({"passed": False, "mode": args.mode, "diagnostic_budget_seconds": args.budget_seconds})
    try:
        fixed = fixture(args.book)
        (args.output / "fixture.json").write_text(json.dumps(fixed, ensure_ascii=False, indent=2), encoding="utf-8")
        report["fixture_sha256"] = digest(json.dumps(fixed, ensure_ascii=False, sort_keys=True))
        report["memory_start"] = memory()
        import torch
        report["environment"] = {"torch": torch.__version__, "torch_threads": torch.get_num_threads(),
            "reuse_cpu_probe": os.getenv("BGE_REUSE_CPU_PROBE", "1") if args.mode == "query" else "0",
            "evidence_selector_fast": os.getenv("EVIDENCE_SELECTOR_FAST", "1"),
            "cuda_available": torch.cuda.is_available(), **{k: os.getenv(k) for k in
            ("BGE_DEVICE", "BGE_FP16", "BGE_RERANKER_DEVICE", "BGE_RERANKER_FP16", "LLM_DEFAULT_MODEL")}}
        if args.mode == "query":
            query_probe(args, report, fixed)
        else:
            forward_probe(args, report, fixed)
    except Exception as error:
        report["error_type"] = type(error).__name__
        emit({"error_type": type(error).__name__})
    finally:
        finish_report(report)
        (args.output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    emit({k: report[k] for k in ("passed", "latency_seconds", "stage_seconds", "cleanup", "error_type") if k in report})
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
