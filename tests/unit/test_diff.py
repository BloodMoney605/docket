"""Pruebas del comparador de resultados."""

from __future__ import annotations

import unittest

from app.core.diff import diff_json


class DiffTests(unittest.TestCase):
    def test_added_removed_and_changed(self):
        old = {"a": 1, "b": {"c": 2}, "d": [1, 2]}
        new = {"a": 2, "b": {"c": 3}, "d": [1, 2, 3], "e": True}
        changes = diff_json(old, new, "root")
        paths = {item["path"]: item for item in changes}
        self.assertEqual(paths["root.a"]["kind"], "changed")
        self.assertEqual(paths["root.b.c"]["new"], 3)
        self.assertEqual(paths["root.d"]["kind"], "changed")
        self.assertEqual(paths["root.e"]["kind"], "added")

    def test_equal_structures_have_no_changes(self):
        self.assertEqual(diff_json({"a": [1, {"b": 2}]}, {"a": [1, {"b": 2}]}), [])
