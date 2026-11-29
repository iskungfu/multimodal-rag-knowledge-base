"""Public BGE clients against a bounded external inference backend.

The SDK double models FlagEmbedding's observed probe-then-encode behavior.
The backend enforces a compute budget rather than spying on private methods.
Real SDK/model equivalence and latency are checked separately on the host.
"""
from types import ModuleType, SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
import threading
import time
import sys

import numpy as np
import pytest

from knowledge.utils.clients.ai_clients import AIClients


class ComputeBudgetExceeded(Exception):
    pass


class Tensor:
    def __init__(self, values):
        self.values = np.asarray(values, dtype=np.int64)
        self.shape = self.values.shape
        self.dtype = "int64"
        self.device = SimpleNamespace(type="cpu")

    def detach(self):
        return self

    def clone(self):
        return Tensor(self.values.copy())

    def equal(self, other):
        return isinstance(other, Tensor) and np.array_equal(self.values, other.values)


class BudgetBackend:
    training = False

    def __init__(self):
        self.remaining = 0
        self.capacity = 100
        self.bias = 0
        self.after_probe = None

    def __call__(self, *args, **kwargs):
        return self.forward(*args, **kwargs)

    def forward(self, inputs, **options):
        if len(inputs["input_ids"].values) > self.capacity:
            raise RuntimeError("batch exceeds external capacity")
        if self.remaining <= 0:
            raise ComputeBudgetExceeded("inference budget exhausted")
        self.remaining -= 1
        values = inputs["input_ids"].values + self.bias + options.get("offset", 0)
        return {"dense": values.astype(float).tolist(), "sparse": [{int(v[0]): 1.0} for v in values]}


class EmbeddingSDK:
    """Third-party API double: a one-batch capacity probe followed by encoding."""
    def __init__(self, **kwargs):
        self.backend = BudgetBackend()
        self.model = SimpleNamespace(model=self.backend, target_devices=["cpu"], passage_max_length=512,
                                     tokenizer="existing-tokenizer")
        self._encode_config = {"batch_size": 16}
        self.dim = {"dense": 1}

    def encode_documents(self, texts, batch_size=16):
        while True:
            inputs = {"input_ids": Tensor([[len(text)] for text in texts[:batch_size]])}
            try:
                self.model.model(inputs, return_dense=True)
                break
            except RuntimeError:
                batch_size = max(1, batch_size * 3 // 4)
        if self.backend.after_probe:
            self.backend.after_probe(inputs)
        result = {"dense": [], "sparse": []}
        for start in range(0, len(texts), batch_size):
            batch = {"input_ids": Tensor([[len(text)] for text in texts[start:start + batch_size]])}
            value = self.model.model(batch, return_dense=True)
            result["dense"].extend(value["dense"])
            result["sparse"].extend(value["sparse"])
        return result

    encode_queries = encode_documents
    __call__ = encode_documents


@pytest.fixture
def tensor_api(monkeypatch):
    tensor_api = ModuleType("torch")
    tensor_api.is_tensor = lambda value: isinstance(value, Tensor)
    tensor_api.is_grad_enabled = lambda: False
    monkeypatch.setitem(sys.modules, "torch", tensor_api)
    return tensor_api


@pytest.fixture
def embedding_client(monkeypatch, tensor_api):
    sdk = ModuleType("pymilvus.model.hybrid")
    sdk.BGEM3EmbeddingFunction = EmbeddingSDK
    monkeypatch.setitem(sys.modules, "pymilvus.model.hybrid", sdk)
    monkeypatch.setenv("BGE_M3_PATH", "external-test-model")
    monkeypatch.setenv("BGE_DEVICE", "cpu")
    monkeypatch.setenv("BGE_FP16", "False")
    monkeypatch.setattr(AIClients, "_bge_m3_client", None)
    return AIClients.get_bge_m3_client()


def test_document_encoding_completes_with_one_batch_compute_budget(embedding_client):
    embedding_client.model.model.remaining = 1
    assert embedding_client.encode_documents(["abc", "x"]) == {
        "dense": [[3.0], [1.0]], "sparse": [{3: 1.0}, {1: 1.0}]}


@pytest.mark.parametrize("method", ["encode_documents", "encode_queries", "__call__"])
def test_embedding_batches_preserve_input_order_with_one_compute_per_batch(embedding_client, method):
    embedding_client.model.model.remaining = 2
    assert getattr(embedding_client, method)(["a", "bbbb", "cc"], batch_size=2) == {
        "dense": [[1.0], [4.0], [2.0]], "sparse": [{1: 1.0}, {4: 1.0}, {2: 1.0}]}


class RerankerSDK:
    def __init__(self, **kwargs):
        self.model = BudgetBackend()
        self.target_devices = ["cpu"]

    def compute_score(self, pairs, batch_size=128, **options):
        while True:
            inputs = {"input_ids": Tensor([[len(q) + len(t)] for q, t in pairs[:batch_size]])}
            try:
                self.model(inputs, **options)
                break
            except RuntimeError:
                batch_size = max(1, batch_size * 3 // 4)
        if self.model.after_probe:
            self.model.after_probe(inputs, options)
        result = []
        for start in range(0, len(pairs), batch_size):
            batch = {"input_ids": Tensor([[len(q) + len(t)] for q, t in pairs[start:start + batch_size]])}
            result.extend(row[0] for row in self.model(batch, **options)["dense"])
        return result


@pytest.fixture
def reranker_client(monkeypatch, tensor_api):
    sdk = ModuleType("FlagEmbedding")
    sdk.FlagReranker = RerankerSDK
    monkeypatch.setitem(sys.modules, "FlagEmbedding", sdk)
    monkeypatch.setenv("BGE_RERANKER_LARGE", "external-test-reranker")
    monkeypatch.setenv("BGE_RERANKER_DEVICE", "cpu")
    monkeypatch.setenv("BGE_RERANKER_FP16", "False")
    monkeypatch.setattr(AIClients, "_bge_reranker_client", None)
    return AIClients.get_bge_m3_rerank_client()


def test_reranking_completes_with_one_batch_compute_budget(reranker_client):
    reranker_client.model.remaining = 1
    assert reranker_client.compute_score([("问", "证据"), ("x", "abcd")]) == [3.0, 5.0]


def test_reranking_batches_preserve_scores_and_options(reranker_client):
    reranker_client.model.remaining = 2
    assert reranker_client.compute_score([("q", "a"), ("q", "bbbb"), ("q", "cc")],
                                        batch_size=2, offset=10) == [12.0, 15.0, 13.0]


@pytest.fixture(params=["embedding", "reranking"])
def boundary(request):
    if request.param == "embedding":
        client = request.getfixturevalue("embedding_client")
        def invoke(texts, **kwargs):
            return [row[0] for row in client.encode_queries(texts, **kwargs)["dense"]]
        return client.model.model, invoke
    client = request.getfixturevalue("reranker_client")
    return client.model, lambda texts, **kwargs: client.compute_score([("", text) for text in texts], **kwargs)


def test_capacity_fallback_preserves_every_output(boundary):
    backend, invoke = boundary
    backend.capacity = 2
    backend.remaining = 2
    assert invoke(["a", "bbb", "cc"], batch_size=3) == [1.0, 3.0, 2.0]


def test_each_request_observes_current_backend_results(boundary):
    backend, invoke = boundary
    backend.remaining = 1
    assert invoke(["abc"]) == [3.0]
    backend.bias = 10
    backend.remaining = 1
    assert invoke(["abc"]) == [13.0]


def test_failed_request_releases_probe_and_next_request_recovers(boundary):
    backend, invoke = boundary
    def fail(*args):
        raise ValueError("external output conversion failed")
    backend.after_probe = fail
    backend.remaining = 1
    with pytest.raises(ValueError, match="external output conversion failed"):
        invoke(["abc"])
    backend.after_probe = None
    backend.bias = 10
    backend.remaining = 1
    assert invoke(["abc"]) == [13.0]


def test_concurrent_requests_keep_distinct_outputs(boundary):
    backend, invoke = boundary
    backend.remaining = 2
    barrier = threading.Barrier(2)
    def run(texts):
        barrier.wait(timeout=5)
        return invoke(texts)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(run, ["a"])
        second = pool.submit(run, ["bbbb"])
        assert (first.result(timeout=10), second.result(timeout=10)) == ([1.0], [4.0])


def test_changed_forward_options_are_computed(reranker_client):
    reranker_client.model.remaining = 2
    def change_options(inputs, options):
        options["offset"] = 10
    reranker_client.model.after_probe = change_options
    assert reranker_client.compute_score([("q", "a")]) == [12.0]


@pytest.mark.parametrize("sdk_type, fixture_name", [(EmbeddingSDK, "embedding_client"), (RerankerSDK, "reranker_client")])
def test_unknown_sdk_layout_remains_usable(request, monkeypatch, sdk_type, fixture_name):
    original = sdk_type.__init__
    def initialize(self, **options):
        original(self, **options)
        delattr(self.model if sdk_type is EmbeddingSDK else self, "target_devices")
    monkeypatch.setattr(sdk_type, "__init__", initialize)
    client = request.getfixturevalue(fixture_name)
    if fixture_name == "embedding_client":
        client.model.model.remaining = 2
        assert client.encode_queries(["abc"])["dense"] == [[3.0]]
    else:
        client.model.remaining = 2
        assert client.compute_score([("a", "bc")]) == [3.0]


@pytest.mark.parametrize("fixture_name", ["embedding_client", "reranker_client"])
def test_rollback_uses_unmodified_sdk(request, monkeypatch, fixture_name):
    monkeypatch.setenv("BGE_REUSE_CPU_PROBE", "0")
    client = request.getfixturevalue(fixture_name)
    if fixture_name == "embedding_client":
        client.model.model.remaining = 2
        assert client.encode_queries(["abc"])["dense"] == [[3.0]]
        assert client.model.model.remaining == 0
    else:
        client.model.remaining = 2
        assert client.compute_score([("a", "bc")]) == [3.0]
        assert client.model.remaining == 0


def test_mutated_input_tensor_is_not_mistaken_for_probe(request, monkeypatch):
    def encode(self, texts):
        inputs = {"input_ids": Tensor([[3]])}
        self.model.model(inputs)
        inputs["input_ids"].values[0, 0] = 8
        return self.model.model(inputs)
    monkeypatch.setattr(EmbeddingSDK, "encode_documents", encode)
    client = request.getfixturevalue("embedding_client")
    client.model.model.remaining = 2
    assert client.encode_documents(["abc"])["dense"] == [[8.0]]


@pytest.mark.parametrize("sdk_type, fixture_name", [(EmbeddingSDK, "embedding_client"), (RerankerSDK, "reranker_client")])
def test_accelerated_devices_keep_original_sdk(request, monkeypatch, sdk_type, fixture_name):
    original = sdk_type.__init__
    def initialize(self, **options):
        original(self, **options)
        (self.model if sdk_type is EmbeddingSDK else self).target_devices = ["cuda:0"]
    monkeypatch.setattr(sdk_type, "__init__", initialize)
    client = request.getfixturevalue(fixture_name)
    if fixture_name == "embedding_client":
        client.model.model.remaining = 2
        assert client.encode_queries(["abc"])["dense"] == [[3.0]]
        assert client.model.model.remaining == 0
    else:
        client.model.remaining = 2
        assert client.compute_score([("a", "bc")]) == [3.0]
        assert client.model.remaining == 0


def test_embedding_metadata_remains_available(embedding_client):
    assert embedding_client.dim == {"dense": 1}
    assert embedding_client.model.tokenizer == "existing-tokenizer"
    assert embedding_client._encode_config == {"batch_size": 16}


@pytest.mark.parametrize("bypass", ["training", "gradients"])
def test_training_or_gradients_do_not_reuse_inference(boundary, tensor_api, bypass):
    backend, invoke = boundary
    backend.remaining = 2
    if bypass == "training":
        backend.training = True
    else:
        tensor_api.is_grad_enabled = lambda: True
    assert invoke(["abc"]) == [3.0]
    assert backend.remaining == 0


def test_concurrent_requests_support_exclusive_sdk_tokenizer(boundary, monkeypatch):
    backend, invoke = boundary
    backend.remaining = 2
    tokenizer = threading.Lock()
    start = threading.Barrier(2)
    def exclusive(function):
        def encode(*args, **kwargs):
            if not tokenizer.acquire(blocking=False):
                raise RuntimeError("external tokenizer already borrowed")
            try:
                time.sleep(0.05)
                return function(*args, **kwargs)
            finally:
                tokenizer.release()
        return encode
    monkeypatch.setattr(EmbeddingSDK, "encode_queries", exclusive(EmbeddingSDK.encode_queries))
    monkeypatch.setattr(RerankerSDK, "compute_score", exclusive(RerankerSDK.compute_score))
    def run(texts):
        start.wait(timeout=5)
        return invoke(texts)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.submit(run, ["a"]), pool.submit(run, ["bbbb"])
        assert (first.result(timeout=10), second.result(timeout=10)) == ([1.0], [4.0])
