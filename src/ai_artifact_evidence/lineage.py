"""Bounded directed-graph validation without recursion or invented lineage."""

from collections import deque


def validate_lineage(ids: set[str], links: tuple[dict, ...]) -> dict:
    """Return dangling-edge indices and whether the known-endpoint graph cycles."""
    missing = []
    adjacency = {key: set() for key in ids}
    indegree = dict.fromkeys(ids, 0)
    for index, link in enumerate(links):
        source, target = link["from"], link["to"]
        if source not in ids or target not in ids:
            missing.append(index)
        elif target not in adjacency[source]:
            adjacency[source].add(target)
            indegree[target] += 1
    ready = deque(sorted(key for key, degree in indegree.items() if degree == 0))
    visited = 0
    while ready:
        node = ready.popleft()
        visited += 1
        for target in sorted(adjacency[node]):
            indegree[target] -= 1
            if indegree[target] == 0:
                ready.append(target)
    return {"broken_link_indexes": missing, "cycle_detected": visited != len(ids)}
