import contextlib
import io
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from netops_labs.learning.backup import BackupError, Backups, BackupSchedule, finish_restore, restore_once
from netops_labs.learning.store import DATABASE_NAME, LearningStore

try:
    from netops_labs.web.__main__ import read_options
except SystemExit:
    read_options = None


class BackupFolderTestCase(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.data = Path(temporary.name) / "data"
        self.copies = Path(temporary.name) / "copies"
        self.copies.mkdir()
        self.backups = Backups(self.data, self.copies, "home", keep=2)
        printed = contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())
        for output in printed:
            output.__enter__()
            self.addCleanup(output.__exit__, None, None, None)

    def store(self):
        return LearningStore(self.data / DATABASE_NAME)

    def names(self):
        return sorted(path.name for path in self.copies.iterdir())


class BackupTests(BackupFolderTestCase):
    def test_keeps_the_newest_copies_and_everything_that_is_not_its_own(self):
        self.store()
        others = ["learning-home-2-20200101-000000.sqlite3", "learning-work-20200101-000000.sqlite3", "photo.jpg"]
        for name in [*others, *(f"learning-home-2020010{day}-000000.sqlite3" for day in (1, 2, 3))]:
            (self.copies / name).touch()
        newest = self.backups.back_up()
        self.assertEqual(self.names(), sorted([*others, "learning-home-20200103-000000.sqlite3", newest.name]))

    def test_a_failed_backup_leaves_the_older_copies(self):
        self.data.mkdir()
        (self.data / DATABASE_NAME).write_text("not a database, but long enough to be read as one" * 100)
        old = self.copies / "learning-home-20200101-000000.sqlite3"
        old.touch()
        with self.assertRaises(BackupError):
            self.backups.back_up()
        self.assertEqual(self.names(), [old.name])

    def test_does_not_create_a_missing_share(self):
        self.store()
        with self.assertRaises(BackupError):
            Backups(self.data, self.copies / "missing").back_up()

    def test_goes_back_to_a_copy_when_the_site_starts_again(self):
        store = self.store()
        store.finish_lesson("before")
        self.backups.back_up()
        store.finish_lesson("after")
        self.backups.prepare_restore("latest")
        self.assertEqual(store.finished_lessons(), {"before", "after"})
        (self.data / f"{DATABASE_NAME}-journal").write_text("belongs to the old database")

        self.assertTrue(finish_restore(self.data))
        self.assertEqual(self.store().finished_lessons(), {"before"})
        self.assertFalse((self.data / f"{DATABASE_NAME}-journal").exists())
        self.assertTrue((self.data / "replaced-by-restore.sqlite3").exists())
        self.assertFalse(finish_restore(self.data))

    def test_moves_to_a_new_site_with_an_empty_data_folder(self):
        self.store().finish_lesson("one")
        copy = self.backups.back_up()
        new_data = self.data / "elsewhere"
        Backups(new_data, self.copies, "work").prepare_restore(copy.name)
        finish_restore(new_data)
        self.assertEqual(LearningStore(new_data / DATABASE_NAME).finished_lessons(), {"one"})

    def test_a_copy_named_in_the_settings_is_restored_once(self):
        self.store().finish_lesson("before")
        copy = self.backups.back_up().name
        # A newer version changed the database, so this version cannot open it.
        with contextlib.closing(sqlite3.connect(self.data / DATABASE_NAME)) as database:
            database.execute("PRAGMA user_version = 99")
        with self.assertRaises(RuntimeError):
            self.store()

        self.assertTrue(restore_once(self.backups, copy))
        store = self.store()
        store.finish_lesson("after")
        self.assertFalse(restore_once(self.backups, copy))
        self.assertEqual(store.finished_lessons(), {"before", "after"})

    def test_a_failed_restore_changes_nothing_and_is_tried_again(self):
        self.store().finish_lesson("one")
        for _ in range(2):
            with self.assertRaises(BackupError):
                restore_once(self.backups, "learning-home-20200101-000000.sqlite3")
        self.assertEqual(self.store().finished_lessons(), {"one"})

    def test_refuses_a_copy_it_cannot_use(self):
        for name, content in {"broken": b"x" * 5000, "empty": b""}.items():
            (self.copies / name).write_bytes(content)
            with self.subTest(name), self.assertRaises(BackupError):
                self.backups.prepare_restore(name)
        with self.assertRaises(BackupError):
            self.backups.prepare_restore("latest")
        self.assertEqual(list(self.data.iterdir()), [])


class BackupScheduleTests(BackupFolderTestCase):
    def setUp(self):
        super().setUp()
        self.now = datetime.now(timezone.utc)
        self.schedule = BackupSchedule(self.backups, now=lambda: self.now)

    def test_backs_up_once_a_night_and_catches_up(self):
        self.store()
        self.schedule.back_up_if_due()
        self.schedule.back_up_if_due()
        self.assertEqual(len(self.names()), 1)
        (self.copies / self.names()[0]).rename(self.copies / "learning-home-20200101-000000.sqlite3")
        self.schedule.back_up_if_due()
        self.assertEqual(len(self.names()), 2)
        self.assertTrue(self.schedule.status()["working"])

    def test_says_when_backups_fail_and_tries_again_later(self):
        self.store()
        self.assertTrue(self.schedule.status()["working"])
        self.copies.rmdir()
        self.schedule.back_up_if_due()
        self.assertFalse(self.schedule.status()["working"])
        self.copies.mkdir()
        self.schedule.back_up_if_due()
        self.assertEqual(self.names(), [])
        self.now += timedelta(hours=2)
        self.schedule.back_up_if_due()
        self.assertTrue(self.schedule.status()["working"])

    def test_says_when_the_last_copy_is_old(self):
        self.store()
        self.backups.back_up()
        self.now += timedelta(hours=37)
        self.assertFalse(self.schedule.status()["working"])

    def test_backs_up_before_an_update_only(self):
        self.schedule.back_up_before_update("1")
        self.assertEqual(self.names(), [])
        self.store()
        self.schedule.back_up_before_update("1")
        self.assertEqual(self.names(), [])
        self.schedule.back_up_before_update("2")
        self.assertEqual(len(self.names()), 1)


@unittest.skipIf(read_options is None, "needs install/requirements-web.txt")
class OptionsTests(unittest.TestCase):
    ENVIRONMENT = {
        "NETOPS_HOST": "0.0.0.0",
        "NETOPS_PORT": "9000",
        "NETOPS_ALLOWED_HOSTS": "labs.example, other.example",
        "NETOPS_GNS3_SERVER": "http://gns3.example",
        "NETOPS_DATA_DIR": "/data",
        "NETOPS_BACKUP_DIR": "/backup",
        "NETOPS_INSTANCE": "home",
        "NETOPS_RESTORE": "learning-home-20260101-030000.sqlite3",
    }

    def test_reads_the_environment(self):
        with patch.dict("os.environ", self.ENVIRONMENT):
            options = read_options([])
        self.assertEqual((options.host, options.port), ("0.0.0.0", 9000))
        self.assertEqual(options.allowed_host, ["labs.example", "other.example"])
        self.assertEqual((options.server, options.data_dir), ("http://gns3.example", Path("/data")))
        self.assertEqual((options.backup_dir, options.instance), (Path("/backup"), "home"))
        self.assertEqual(options.restore, "learning-home-20260101-030000.sqlite3")

    def test_the_command_line_wins(self):
        with patch.dict("os.environ", self.ENVIRONMENT):
            options = read_options(["--port", "1", "--allowed-host", "mine.example"])
        self.assertEqual((options.port, options.allowed_host), (1, ["mine.example"]))


if __name__ == "__main__":
    unittest.main()
