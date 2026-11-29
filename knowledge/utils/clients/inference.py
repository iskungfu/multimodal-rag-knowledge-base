"""Reuse FlagEmbedding's CPU capacity probe within one public client call.

FlagEmbedding 1.3.5 calculates the first batch once to establish capacity, then
calculates it again in its encoding loop. Keep its tokenization, batching,
fallback and output conversion intact. Only the immediately repeated, identical
first successful forward can reuse its result; nothing survives the call.
"""
from collections.abc import Mapping
from contextlib import contextmanager
import os
import threading


class _ProbeScope:
    def __init__(self, model):
        self.model = model
        self.local = threading.local()
        # Fast tokenizers mutate truncation/padding configuration during encode.
        # Serialize callers of this shared CPU client, including tokenization.
        self.lock = threading.RLock()
        self.original = model.forward
        model.forward = self.forward

    @contextmanager
    def call(self):
        with self.lock:
            previous = getattr(self.local, "state", None)
            state = {"pending": True}
            self.local.state = state
            try:
                yield
            finally:
                state.clear()
                self.local.state = previous

    def forward(self, *args, **kwargs):
        import torch
        state = getattr(self.local, "state", None)
        if state is None or not state.get("pending") or self.model.training or torch.is_grad_enabled():
            return self.original(*args, **kwargs)
        inputs = (args, kwargs)
        if "inputs" in state:
            # One opportunity only: do not turn later/repeated batches into a cache.
            same = _same(inputs, state["inputs"], torch)
            output = state.get("output")
            state.clear()
            if same:
                return output
            return self.original(*args, **kwargs)
        # Failed capacity attempts are never retained; SDK batch-size fallback remains.
        output = self.original(*args, **kwargs)
        try:
            state["inputs"] = _snapshot(inputs, torch)
            state["output"] = output
        except TypeError:
            state.clear()
        return output


def _snapshot(value, torch):
    if torch.is_tensor(value):
        if value.device.type != "cpu":
            raise TypeError("CPU tensors required")
        return value.detach().clone()
    if isinstance(value, Mapping):
        return {key: _snapshot(item, torch) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return type(value)(_snapshot(item, torch) for item in value)
    if value is None or type(value) in (str, int, float, bool):
        return value
    raise TypeError("unsupported inference argument")


def _same(left, right, torch):
    if torch.is_tensor(left):
        return (torch.is_tensor(right) and left.device.type == "cpu" and left.dtype == right.dtype
                and left.shape == right.shape and left.equal(right))
    if isinstance(left, Mapping):
        return (isinstance(right, Mapping) and left.keys() == right.keys()
                and all(_same(left[key], right[key], torch) for key in left))
    if isinstance(left, (tuple, list)):
        return (type(left) is type(right) and len(left) == len(right)
                and all(_same(a, b, torch) for a, b in zip(left, right)))
    return type(left) is type(right) and left == right


class _EmbeddingClient:
    def __init__(self, client):
        self._client = client
        self._scope = _ProbeScope(client.model.model)

    def __getattr__(self, name):
        return getattr(self._client, name)

    def encode_documents(self, *args, **kwargs):
        with self._scope.call():
            return self._client.encode_documents(*args, **kwargs)

    def encode_queries(self, *args, **kwargs):
        with self._scope.call():
            return self._client.encode_queries(*args, **kwargs)

    def __call__(self, *args, **kwargs):
        with self._scope.call():
            return self._client(*args, **kwargs)


def reuse_embedding_probe(client):
    """Keep non-CPU clients unchanged; an environment switch permits rollback."""
    embedder = getattr(client, "model", None)
    if (os.getenv("BGE_REUSE_CPU_PROBE", "1").lower() in {"0", "false", "no"}
            or getattr(embedder, "target_devices", None) != ["cpu"]
            or not callable(getattr(getattr(embedder, "model", None), "forward", None))):
        return client
    return _EmbeddingClient(client)


class _RerankerClient:
    def __init__(self, client):
        self._client = client
        self._scope = _ProbeScope(client.model)

    def __getattr__(self, name):
        return getattr(self._client, name)

    def compute_score(self, *args, **kwargs):
        with self._scope.call():
            return self._client.compute_score(*args, **kwargs)


def reuse_reranker_probe(client):
    """Reuse the CPU capacity probe without changing score conversion or order."""
    if (os.getenv("BGE_REUSE_CPU_PROBE", "1").lower() in {"0", "false", "no"}
            or getattr(client, "target_devices", None) != ["cpu"]
            or not callable(getattr(getattr(client, "model", None), "forward", None))):
        return client
    return _RerankerClient(client)
