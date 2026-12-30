import tempfile
import unittest
from pathlib import Path
from unittest import mock

import steam_auto_obs as app


class Watching(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.proc = Path(temp.name)
        patch = mock.patch.object(app, "PROC", self.proc)
        patch.start()
        self.addCleanup(patch.stop)

    def add(self, pid, name, arguments, state="S", env=b""):
        folder = self.proc / str(pid)
        folder.mkdir()
        (folder / "comm").write_text(name + "\n")
        (folder / "stat").write_text(f"{pid} ({name}) {state} 1 1")
        (folder / "cmdline").write_bytes(b"\0".join(arguments) + b"\0")
        (folder / "environ").write_bytes(env)

    def test_finds_only_live_games(self):
        launch = [b"/x/reaper", b"SteamLaunch", b"AppId=42", b"--", b"game"]
        self.add(1, "reaper", launch, env=b"A=1\0OBS_VKCAPTURE=1\0")
        self.add(2, "reaper", [b"/x/reaper", b"SteamLaunch", b"AppId=43"], state="Z")
        self.add(3, "bash", launch[:2] + [b"AppId=44"])
        self.add(4, "reaper", [b"reaper", b"AppId=45"])
        self.add(5, "reaper", [b"reaper", b"SteamLaunch", b"AppId=46"])
        games = app.running_games()
        self.assertEqual(set(games), {"42", "46"})
        self.assertTrue(app.capture_enabled(games["42"]))
        self.assertFalse(app.capture_enabled(games["46"]))

    def run_watch(self, *rounds, obs=False, skip=()):
        class Stop(Exception):
            pass
        self.add(9, "reaper", [b"r"], env=b"OBS_VKCAPTURE=1")
        rounds = [dict.fromkeys(r, self.proc / "9") for r in rounds]
        with mock.patch.object(app, "running_games", side_effect=[*rounds, Stop]), \
                mock.patch.object(app, "processes", return_value=[1] if obs else []), \
                mock.patch.object(app, "skipped", return_value=set(skip)), \
                mock.patch.object(app.time, "sleep"), mock.patch("builtins.print"), \
                mock.patch.object(app, "open_obs") as opened:
            with self.assertRaises(Stop):
                app.watch()
        return opened.call_count

    def test_opens_once_per_start(self):
        self.assertEqual(self.run_watch([], ["1"], ["1"], [], ["1"]), 2)

    def test_does_not_open(self):
        self.assertEqual(self.run_watch(["1"], ["1"]), 0)               # already running
        for folder in self.proc.iterdir():
            folder.rename(self.proc / "old")
        self.assertEqual(self.run_watch([], ["1"], skip=["1"]), 0)      # skipped

    def test_obs_already_open(self):
        self.assertEqual(self.run_watch([], ["1"], obs=True), 0)

    def test_bad_config(self):
        file = self.proc / "config.json"
        with mock.patch.object(app, "CONFIG", file), mock.patch("builtins.print"):
            self.assertEqual(app.skipped(), set())
            for text in ("nope", "[]", '{"skip": 3}'):
                file.write_text(text)
                self.assertEqual(app.skipped(), set())
            file.write_text('{"skip": [1, "2"]}')
            self.assertEqual(app.skipped(), {"1", "2"})


if __name__ == "__main__":
    unittest.main()
