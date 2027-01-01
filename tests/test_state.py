"""Standard-library test-suite for 赛博上香.

Run from the project root:
    python -X utf8 -m unittest discover -s tests -v
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from cyber_incense.state import AppState, StateStore, _parse  # noqa: E402


class StateStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="incense-test-")
        self.dir = Path(self.tmp.name)
        self.store = StateStore(self.dir)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_fresh_store_is_zero_and_unlit(self) -> None:
        state, notice = self.store.load()
        self.assertEqual(state.count, 0)
        self.assertIsNone(state.position)
        self.assertIsNone(notice)
        self.assertFalse(self.store.path.exists())

    def test_round_trip_preserves_everything(self) -> None:
        original = AppState(count=42, position=(1180, 72), pinned=False)
        self.store.save(original)
        loaded, notice = self.store.load()
        self.assertEqual(loaded, original)
        self.assertIsNone(notice)

    def test_repeated_saves_are_atomic_and_leak_no_temp_files(self) -> None:
        for n in range(1, 31):
            self.store.save(AppState(count=n, position=(n, n + 1)))
        loaded, _ = self.store.load()
        self.assertEqual(loaded.count, 30)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["state.json"])

    def test_large_count_is_supported(self) -> None:
        self.store.save(AppState(count=1_000_000_000_000))
        loaded, _ = self.store.load()
        self.assertEqual(loaded.count, 1_000_000_000_000)

    def test_untrusted_json_values_are_rejected(self) -> None:
        bad_payloads = [
            {"count": -1},
            {"count": "5"},
            {"count": True},
            {"count": 1.5},
            {"count": 10**13},
            {"count": 1, "position": "1,2"},
            {"count": 1, "position": [1]},
            {"count": 1, "position": [1, "2"]},
            {"count": 1, "position": [200000, 0]},
            {"count": 1, "pinned": "yes"},
            {"count": 1, "version": 99},
            [],
            "state",
            None,
        ]
        for payload in bad_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    _parse(payload)

    def test_unknown_extra_fields_are_ignored(self) -> None:
        state = _parse({"version": 1, "count": 9, "future": {"x": 1}})
        self.assertEqual(state.count, 9)

    def test_damaged_file_is_preserved_and_recovered(self) -> None:
        self.store.path.parent.mkdir(parents=True, exist_ok=True)
        self.store.path.write_text("{ this is not json", encoding="utf-8")
        state, notice = self.store.load()
        self.assertEqual(state.count, 0)
        self.assertIsNotNone(notice)
        backups = list(self.dir.glob("state.corrupt-*.json"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text(encoding="utf-8"), "{ this is not json")
        self.assertFalse(self.store.path.exists())
        # Saving after recovery creates a clean ledger again.
        self.store.save(state)
        again, notice = self.store.load()
        self.assertEqual(again.count, 0)
        self.assertIsNone(notice)

    def test_non_object_json_recovers(self) -> None:
        self.dir.mkdir(exist_ok=True)
        self.store.path.write_text("[1,2,3]", encoding="utf-8")
        state, notice = self.store.load()
        self.assertEqual(state.count, 0)
        self.assertIsNotNone(notice)

    def test_corrupt_backup_names_do_not_collide(self) -> None:
        self.store.path.write_text("bad-1", encoding="utf-8")
        first, _ = self.store.load()
        self.store.path.write_text("bad-2", encoding="utf-8")
        second, _ = self.store.load()
        self.assertEqual(len(list(self.dir.glob("state.corrupt-*.json"))), 2)

    def test_english_error_message_can_use_same_shape(self) -> None:
        # Sanity: JSON written by the app is UTF-8 and human readable.
        self.store.save(AppState(count=7, position=(10, 20)))
        raw = self.store.path.read_text(encoding="utf-8")
        data = json.loads(raw)
        self.assertEqual(data, {"version": 1, "count": 7, "position": [10, 20], "pinned": True})

    def test_environment_override_for_data_dir(self) -> None:
        custom = self.dir / "custom-ledger"
        old = os.environ.get("CYBER_INCENSE_DATA_DIR")
        os.environ["CYBER_INCENSE_DATA_DIR"] = str(custom)
        try:
            self.assertEqual(StateStore().directory, custom)
        finally:
            if old is None:
                os.environ.pop("CYBER_INCENSE_DATA_DIR", None)
            else:
                os.environ["CYBER_INCENSE_DATA_DIR"] = old


if __name__ == "__main__":
    unittest.main()
