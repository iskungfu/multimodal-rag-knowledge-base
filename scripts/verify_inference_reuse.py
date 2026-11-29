"""Compare production CPU probe reuse with the unmodified SDK on fixed inputs."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import hashlib
from importlib.metadata import version
import json
import logging
import os
from pathlib import Path
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.acceptance_report import begin_report, finish_report
ENTRY_REPORT = begin_report({}) if __name__ == "__main__" else None


def embedding_value(value):
    sparse = value["sparse"].tocsr()
    return {"dense": value["dense"], "sparse": [
        dict(zip(sparse.indices[sparse.indptr[i]:sparse.indptr[i + 1]].tolist(),
                 sparse.data[sparse.indptr[i]:sparse.indptr[i + 1]].tolist()))
        for i in range(sparse.shape[0])]}


def compare_scores(actual, expected):
    import numpy as np
    a, b = np.asarray(actual), np.asarray(expected)
    error = float(np.max(np.abs(a - b))) if a.shape == b.shape else None
    same_order = np.argsort(-a).tolist() == np.argsort(-b).tolist()
    return {"equivalent": error is not None and error <= 1e-6 and same_order,
            "max_score_error": error, "same_order": same_order}


def verify(args, report):
    import inspect
    import torch
    from scripts.diagnose_rag_latency import fixture, summary, compare_vectors, emit, memory
    from knowledge.utils.clients.ai_clients import AIClients
    from knowledge.utils.clients.inference import reuse_embedding_probe, reuse_reranker_probe

    fixed = fixture(args.book)
    report["fixture_sha256"] = hashlib.sha256(json.dumps(fixed, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    report["environment"] = {"versions": {name: version(name) for name in
        ("torch", "FlagEmbedding", "pymilvus", "transformers")}, "threads": torch.get_num_threads(),
        "device": "cpu", "memory": memory()}
    # Construct the baseline via the real factory rollback path, then wrap that
    # same loaded SDK instance with the production adapter for paired comparison.
    os.environ["BGE_REUSE_CPU_PROBE"] = "0"
    if args.mode == "embedding":
        baseline = AIClients.get_bge_m3_client()
        os.environ["BGE_REUSE_CPU_PROBE"] = "1"
        optimized = reuse_embedding_probe(baseline)
        backbone = baseline.model.model.model
        implementation = baseline.model.encode_single_device
        compare = compare_vectors
        def invoke(client, texts, method="encode_documents"):
            return embedding_value(getattr(client, method)(texts))
        workloads = {"book_8_chunks": fixed["texts"], "question": [fixed["question"]]}
        report["max_length"] = baseline.model.passage_max_length
        report["untruncated_tokens"] = [len(baseline.model.tokenizer.encode(text)) for text in fixed["texts"]]
    else:
        captured = json.loads(args.rerank_fixture.read_text(encoding="utf-8"))
        report["rerank_fixture_sha256"] = hashlib.sha256(args.rerank_fixture.read_bytes()).hexdigest()
        baseline = AIClients.get_bge_m3_rerank_client()
        os.environ["BGE_REUSE_CPU_PROBE"] = "1"
        optimized = reuse_reranker_probe(baseline)
        backbone = baseline.model.base_model
        implementation = baseline.compute_score_single_gpu
        compare = compare_scores
        def invoke(client, pairs, **options):
            return client.compute_score(pairs, **options)
        workloads = {"six_candidates": [(captured["query"], doc.get("vector_excerpt") or doc["content"])
                                        for doc in captured["documents"]]}
        report["candidate_ids"] = [doc["chunk_id"] for doc in captured["documents"]]
        report["max_length"] = baseline.max_length
    if baseline is optimized:
        raise ValueError("production_adapter_not_active")
    source = Path(inspect.getsourcefile(inspect.unwrap(implementation)))
    report["sdk_implementation"] = {"sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "name": source.name}
    (args.output / "sdk-implementation.py").write_bytes(source.read_bytes())
    invoke(optimized, next(iter(workloads.values()))[:1])
    counter = {"forwards": 0}
    def observed(module, inputs):
        counter["forwards"] += 1
    handle = backbone.register_forward_pre_hook(observed)
    report["workloads"] = {}
    try:
        for name, inputs in workloads.items():
            records, reference = [], None
            for iteration in range(args.repeats):
                for reuse in ([False, True] if iteration % 2 == 0 else [True, False]):
                    counter["forwards"] = 0
                    start = perf_counter()
                    result = invoke(optimized if reuse else baseline, inputs)
                    elapsed = perf_counter() - start
                    if reference is None:
                        reference = result
                    record = {"iteration": iteration + 1, "reuse": reuse, "seconds": elapsed,
                              "transformer_forwards": counter["forwards"], **compare(result, reference)}
                    records.append(record)
                    emit({"workload": name, **record})
            report["workloads"][name] = {"measurements": records,
                "baseline_seconds": summary([r["seconds"] for r in records if not r["reuse"]]),
                "optimized_seconds": summary([r["seconds"] for r in records if r["reuse"]]),
                "all_equivalent": all(r["equivalent"] for r in records),
                "duplicate_removed": all(r["transformer_forwards"] == (1 if r["reuse"] else 2) for r in records)}
            (args.output / "partial.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    finally:
        handle.remove()

    # Short inputs exercise multiple SDK batches and concurrent public calls
    # without making the throughput measurement compete with other CPU jobs.
    short = ["耐心等待趋势。", "Cut losses quickly.", "Wait for the right opportunity."]
    report["regression"] = {}
    if args.mode == "embedding":
        original_batch = baseline._encode_config["batch_size"]
        baseline._encode_config["batch_size"] = 2
        try:
            for method in ("encode_documents", "encode_queries", "__call__"):
                expected = invoke(baseline, short, method)
                report["regression"][method] = compare(invoke(optimized, short, method), expected)
        finally:
            baseline._encode_config["batch_size"] = original_batch
        calls = [[short[0]], [short[1]]]
    else:
        calls = [[("方法", short[0])], [("Losses", short[1])]]
        pairs = [("方法", text) for text in short]
        for normalize in (False, True):
            report["regression"]["batch_normalize_" + str(normalize)] = compare(
                invoke(optimized, pairs, batch_size=2, normalize=normalize),
                invoke(baseline, pairs, batch_size=2, normalize=normalize))
    expected = [invoke(baseline, inputs) for inputs in calls]
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(invoke, optimized, inputs) for inputs in calls]
        for i, future in enumerate(futures):
            report["regression"]["concurrent_" + str(i)] = compare(future.result(timeout=120), expected[i])
    report["passed"] = (all(w["all_equivalent"] and w["duplicate_removed"] for w in report["workloads"].values())
                        and all(v["equivalent"] for v in report["regression"].values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("embedding", "rerank"), required=True)
    parser.add_argument("--book", type=Path, default=ROOT / "temp_data/books/reminiscences-of-a-stock-operator-2026-11-29")
    parser.add_argument("--rerank-fixture", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    if args.output.exists() or args.repeats < 1 or (args.mode == "rerank" and not args.rerank_fixture):
        parser.error("new output directory, positive repeats and rerank fixture required")
    args.output.mkdir(parents=True)
    (args.output / "harness.py").write_bytes(Path(__file__).read_bytes())
    report = begin_report({"passed": False, "mode": args.mode}, entry_report=ENTRY_REPORT)
    try:
        logging.disable(logging.CRITICAL)
        os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_PROGRESS_BARS="1",
                          TOKENIZERS_PARALLELISM="false")
        from dotenv import load_dotenv
        load_dotenv(ROOT / "knowledge/.env")
        verify(args, report)
    except Exception as error:
        report["error_type"] = type(error).__name__
    finally:
        finish_report(report)
        (args.output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("passed", "mode", "error_type") if k in report}), flush=True)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
