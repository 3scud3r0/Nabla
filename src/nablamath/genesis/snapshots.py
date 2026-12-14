"""Append-only experiment snapshots on the existing Nabla content store."""

import json

from ..core.semantic_ir import canonical_json
from ..knowledge import KnowledgeGraph
from ..network.objects import KnowledgeObject
from ..network.objects import canonical_json as encode_object
from ..network.store import ContentStore
from .evidence import replay


def preserve(report, directory):
    """Replay first. Publish the index last so incomplete writes cannot claim a full run."""
    checked = replay(report)
    store = ContentStore(directory)
    ids = []
    for key, node in sorted(report["graph"].items()):
        obj = KnowledgeObject.from_bytes(encode_object(node))
        if store.put(obj) != key:
            raise ValueError("Inconsistent knowledge object")
        ids.append(key)
    index = KnowledgeObject(
        "verification_receipt",
        {"snapshot": canonical_json(report)},
        "MIT",
        checked,
        parents=tuple(ids),
    )
    return store.put(index)


def restore(directory, identifier):
    """Recover a snapshot with digest, link and decision verification."""
    store = ContentStore(directory)
    item = store.get(identifier)
    if item.object_type != "verification_receipt" or len(item.parents) != 6:
        raise ValueError("Invalid experiment index")
    report = json.loads(item.payload["snapshot"])
    graph = KnowledgeGraph(store.get(key) for key in item.parents)
    if {key: node.to_data() for key, node in graph.objects.items()} != report["graph"]:
        raise ValueError("Mismatched graph")
    if replay(report) != item.provenance:
        raise ValueError("Invalid verification record")
    return report


def episodes(report):
    """Export an Evoloop episode per rule identification, retaining the probe trace."""
    replay(report)
    result = report["records"]["D"]["result"]
    trace = result["trace"]
    return {
        "task_id": "genesis-D",
        "family": "cellular",
        "trial": report["seed"],
        "answer": ",".join(trace[-1]["remaining"]),
        "score": float(result["accepted"]),
        "verifier_ok": len(trace[-1]["remaining"]) == 1,
        "attempts": len(trace),
        "tokens": 0,
        "route": "local",
        "trace": trace,
        "expected": result["hidden"],
    }
