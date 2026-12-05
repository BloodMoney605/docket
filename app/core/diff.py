"""Diferencias simples entre dos estructuras JSON."""

from __future__ import annotations

from typing import Any


def diff_json(old: Any, new: Any, path: str = "", *, limit: int = 200) -> list[dict]:
    changes: list[dict] = []

    def walk(left: Any, right: Any, current: str) -> None:
        if len(changes) >= limit:
            return
        if isinstance(left, dict) and isinstance(right, dict):
            for key in sorted(set(left) | set(right)):
                child = f"{current}.{key}" if current else str(key)
                if key not in left:
                    changes.append({"path": child, "kind": "added", "old": None, "new": right[key]})
                elif key not in right:
                    changes.append({"path": child, "kind": "removed", "old": left[key], "new": None})
                else:
                    walk(left[key], right[key], child)
            return
        if isinstance(left, list) and isinstance(right, list):
            if len(left) != len(right):
                changes.append(
                    {
                        "path": current or "[]",
                        "kind": "changed",
                        "old": f"{len(left)} elementos",
                        "new": f"{len(right)} elementos",
                    }
                )
            for index in range(min(len(left), len(right))):
                walk(left[index], right[index], f"{current}[{index}]")
            return
        if left != right:
            changes.append({"path": current or "(raíz)", "kind": "changed", "old": left, "new": right})

    walk(old, new, path)
    return changes
