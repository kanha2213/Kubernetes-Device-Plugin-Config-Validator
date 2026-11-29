"""Depth-first walk over parsed data, recording every node's path.

The result is a ``NodeMap``: an ordered ``{path: value}`` dict with one entry
for every node, containers and leaves alike, in document order.
"""

from __future__ import annotations

from typing import Any

from .models import Path

NodeMap = dict  # dict[Path, Any], insertion order = document order

DEFAULT_MAX_DEPTH = 64
DEFAULT_MAX_NODES = 100_000


class LimitExceeded(Exception):
    """Raised when the document is too deep or has too many nodes."""

    def __init__(self, kind: str, limit: int, path: Path):
        self.kind = kind      # "depth" or "nodes"
        self.limit = limit
        self.path = path
        super().__init__(f"{kind} limit {limit} exceeded")


def walk(data: Any, max_depth: int = DEFAULT_MAX_DEPTH,
         max_nodes: int = DEFAULT_MAX_NODES) -> NodeMap:
    nodes: NodeMap = {}
    stack: list = []  # the current path: push on the way in, pop on the way out

    def visit(node: Any, depth: int) -> None:
        # The depth limit keeps recursion far below Python's ~1000 frame limit.
        if depth > max_depth:
            raise LimitExceeded("depth", max_depth, tuple(stack))
        # The node limit stops YAML alias bombs ("billion laughs"), where a
        # tiny file refers to the same list again and again.
        if len(nodes) >= max_nodes:
            raise LimitExceeded("nodes", max_nodes, tuple(stack))

        nodes[tuple(stack)] = node

        if isinstance(node, dict):
            for key, child in node.items():
                # YAML allows non-string keys (1:, yes:); show them as text.
                stack.append(key if isinstance(key, str) else str(key))
                visit(child, depth + 1)
                stack.pop()
        elif isinstance(node, list):
            for index, child in enumerate(node):
                stack.append(index)
                visit(child, depth + 1)
                stack.pop()

    visit(data, 0)
    return nodes
