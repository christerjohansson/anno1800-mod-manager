"""Tester för aktiveringsfilen (disabledIds)."""

from __future__ import annotations

import json
import unittest

from support import FakeAnnoTestCase

from anno_mod_manager.activation import (
    ActivationError,
    clear_disabled,
    read_disabled,
    write_disabled,
)


class ActivationFileTests(FakeAnnoTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.path = self.user_mods / "activations.json"
        self.backups = self.data_dir / "backups"

    def test_missing_file_reads_as_empty(self) -> None:
        self.assertEqual(read_disabled(self.path), [])

    def test_write_new_file(self) -> None:
        result = write_disabled(self.path, ["b", "a", "a", " "], backup_dir=self.backups)
        self.assertTrue(result.created)
        self.assertIsNone(result.backup)
        self.assertEqual(result.written_ids, ["a", "b"])
        self.assertEqual(read_disabled(self.path), ["a", "b"])
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), {"disabledIds": ["a", "b"]})

    def test_overwrite_makes_backup_and_keeps_other_keys(self) -> None:
        self.path.write_text('{"disabledIds": ["old"], "note": "behåll mig"}', encoding="utf-8")
        result = write_disabled(self.path, ["ny"], backup_dir=self.backups)
        self.assertFalse(result.created)
        self.assertIsNotNone(result.backup)
        self.assertEqual(result.backup.read_text(encoding="utf-8"), '{"disabledIds": ["old"], "note": "behåll mig"}')
        self.assertEqual(result.previous_ids, ["old"])
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(data, {"disabledIds": ["ny"], "note": "behåll mig"})

    def test_backup_names_do_not_collide(self) -> None:
        self.path.write_text('{"disabledIds": []}', encoding="utf-8")
        first = write_disabled(self.path, ["a"], backup_dir=self.backups)
        second = write_disabled(self.path, ["b"], backup_dir=self.backups)
        self.assertNotEqual(first.backup, second.backup)
        self.assertEqual(len(list(self.backups.glob("activations-*.json"))), 2)

    def test_invalid_json_is_never_overwritten(self) -> None:
        self.path.write_text("{trasig", encoding="utf-8")
        with self.assertRaises(ActivationError):
            write_disabled(self.path, ["a"], backup_dir=self.backups)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{trasig")

    def test_wrong_shape_is_rejected(self) -> None:
        self.path.write_text('{"disabledIds": "inte en lista"}', encoding="utf-8")
        with self.assertRaises(ActivationError):
            read_disabled(self.path)

    def test_clear_removes_file_when_nothing_else_left(self) -> None:
        write_disabled(self.path, ["a"], backup_dir=self.backups)
        self.assertTrue(clear_disabled(self.path, backup_dir=self.backups))
        self.assertFalse(self.path.exists())

    def test_clear_keeps_other_keys(self) -> None:
        self.path.write_text('{"disabledIds": ["a"], "note": "kvar"}', encoding="utf-8")
        self.assertFalse(clear_disabled(self.path, backup_dir=self.backups))
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), {"note": "kvar"})
        self.assertEqual(len(list(self.backups.glob("activations-*.json"))), 1)

    def test_clear_on_missing_file(self) -> None:
        self.assertFalse(clear_disabled(self.path, backup_dir=self.backups))

    def test_utf8_ids_roundtrip(self) -> None:
        write_disabled(self.path, ["ÅÄÖ-mod"], backup_dir=self.backups)
        self.assertEqual(read_disabled(self.path), ["ÅÄÖ-mod"])


class IsGameRunningTests(unittest.TestCase):
    """tasklist kan svara med bytes i konsolens teckenkodning – det ska inte krascha."""

    def _run(self, **kwargs: object) -> bool:
        from unittest import mock

        from anno_mod_manager import activation

        with mock.patch.object(activation.os, "name", "nt"):
            with mock.patch.object(activation.subprocess, "run", **kwargs):
                return activation.is_game_running()

    def test_ascii_process_name_is_found(self) -> None:
        from unittest import mock

        fake = mock.Mock(stdout=b"Anno1800.exe                 16952 Console                    1    123 K\r\n")
        self.assertTrue(self._run(return_value=fake))

    def test_non_utf8_output_without_game(self) -> None:
        from unittest import mock

        fake = mock.Mock(stdout=b"\xff\xfe Ingen process \xe4r ig\xe5ng\r\n")
        self.assertFalse(self._run(return_value=fake))

    def test_none_stdout(self) -> None:
        from unittest import mock

        self.assertFalse(self._run(return_value=mock.Mock(stdout=None)))

    def test_tasklist_failure_counts_as_not_running(self) -> None:
        self.assertFalse(self._run(side_effect=OSError("tasklist saknas")))


if __name__ == "__main__":
    unittest.main()
