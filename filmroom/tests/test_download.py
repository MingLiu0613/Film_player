import base64
import contextlib
import io
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import download


MAGNET = (
    "magnet:?xt=urn:btih:25F06895A926F7FACC517528BFA50D7200BB8A8E"
    "&dn=NBA%202026-2027%20%2F%20RS%20%2F%2010.11.2026%20%2F%20"
    "Boston%20Celtics%20%40%20Philadelphia%2076ers%20%5BHD%5D"
)
TEST_ROOT = Path(__file__).resolve().parents[1] / "synthetic-test-root"


class DownloadPlanningTests(unittest.TestCase):
    def test_match_folder_comes_from_magnet(self):
        info_hash, name = download.magnet_details(MAGNET)
        self.assertEqual(info_hash, "25f06895a926f7facc517528bfa50d7200bb8a8e")
        self.assertEqual(name, "2026-11-10 Boston Celtics @ Philadelphia 76ers")

    def test_base32_info_hash_matches_hex_identity(self):
        raw = bytes.fromhex("25f06895a926f7facc517528bfa50d7200bb8a8e")
        encoded = base64.b32encode(raw).decode("ascii")
        info_hash, name = download.magnet_details(
            f"magnet:?xt=urn:btih:{encoded}", "Boston Celtics @ Philadelphia 76ers"
        )
        self.assertEqual(info_hash, raw.hex())
        self.assertEqual(name, "Boston Celtics @ Philadelphia 76ers")

    def test_dry_run_stays_inside_library_and_does_not_write(self):
        with patch.object(download, "ROOT", TEST_ROOT):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(download.start(MAGNET, None, True), 0)
            self.assertIn("2026-11-10 Boston Celtics @ Philadelphia 76ers", output.getvalue())
            self.assertFalse(TEST_ROOT.exists())

    def test_different_hash_cannot_take_over_existing_game_folder(self):
        with patch.object(download, "ROOT", TEST_ROOT), patch.object(
            Path, "exists", return_value=True
        ), patch.object(
            Path, "read_text",
            return_value=json.dumps({"info_hash": "0" * 40, "magnet": "different"}),
        ):
            with self.assertRaisesRegex(ValueError, "different torrent"):
                download.start(MAGNET, None, True)

    def test_stopped_status_clears_stale_speed_and_connections(self):
        status = SimpleNamespace(
            state="downloading",
            total_wanted_done=63848448,
            total_wanted=6766816158,
            progress=0.0094,
            num_peers=28,
            num_seeds=22,
            download_rate=1419673,
        )
        snapshot = download.status_snapshot(status, "stopped")
        self.assertEqual(snapshot["state"], "stopped")
        self.assertEqual(snapshot["downloaded_bytes"], 63848448)
        self.assertEqual(snapshot["download_kib_s"], 0)
        self.assertEqual(snapshot["peers"], 0)


if __name__ == "__main__":
    unittest.main()
