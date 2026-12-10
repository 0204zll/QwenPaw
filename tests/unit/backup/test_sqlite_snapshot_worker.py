# -*- coding: utf-8 -*-
"""Test the stdlib-only backup worker and its production launcher."""

import runpy
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path


_WORKER = (
    Path(__file__).resolve().parents[3]
    / "src/qwenpaw/backup/_ops/sqlite_snapshot.py"
)
_stage_workspace_files = runpy.run_path(str(_WORKER))["stage_workspace_files"]


class TestWorkspaceSnapshotWorker(unittest.TestCase):
    """Use real child processes with controlled source and staging paths."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.staging = self.root / "staging"
        self.staging.mkdir()

    def test_destination_open_error_fails_staging(self) -> None:
        source = self.root / "notes.txt"
        content = b"a readable workspace note"
        source.write_bytes(content)
        (self.staging / "0").mkdir()

        with self.assertRaisesRegex(RuntimeError, "SQLite snapshot failed"):
            _stage_workspace_files([source], self.staging)
        self.assertEqual(source.read_bytes(), content)

    def test_missing_plain_source_does_not_prevent_staging_other_files(
        self,
    ) -> None:
        available = self.root / "available.txt"
        content = b"workspace note\n" * 150_000
        available.write_bytes(content)
        empty = self.root / "empty.txt"
        empty.touch()

        snapshots, sidecars = _stage_workspace_files(
            [self.root / "removed.txt", available, empty],
            self.staging,
        )

        self.assertEqual(set(snapshots), {str(available), str(empty)})
        self.assertEqual(Path(snapshots[str(available)]).read_bytes(), content)
        self.assertEqual(Path(snapshots[str(empty)]).read_bytes(), b"")
        self.assertFalse(sidecars)

    def test_sqlite_wal_snapshot_remains_readable(self) -> None:
        source = self.root / "sessions.db"
        with closing(sqlite3.connect(source)) as database:
            database.execute("PRAGMA journal_mode=WAL")
            database.execute("CREATE TABLE notes (value TEXT)")
            database.execute("INSERT INTO notes VALUES ('committed')")
            database.commit()
            database.execute("INSERT INTO notes VALUES ('uncommitted')")
            wal = source.with_suffix(".db-wal")
            shm = source.with_suffix(".db-shm")
            snapshots, sidecars = _stage_workspace_files(
                [source, wal, shm],
                self.staging,
            )
            self.assertEqual(set(snapshots), {str(source)})
            self.assertIn(str(wal), sidecars)

        with closing(sqlite3.connect(snapshots[str(source)])) as snapshot:
            rows = snapshot.execute("SELECT value FROM notes").fetchall()
            self.assertEqual(rows, [("committed",)])
            self.assertEqual(
                snapshot.execute("PRAGMA journal_mode").fetchone(),
                ("delete",),
            )


if __name__ == "__main__":
    unittest.main()
