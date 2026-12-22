"""Regression tests for lost harvest gains (2026-12-19 … 21): python -m unittest discover tests"""
import datetime as dt
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "notebooks")]
import harvest as H  # noqa: E402
import scheduler as S  # noqa: E402
from elf.sim import load_submission, write_submission  # noqa: E402


class HTTPErr(Exception):
    def __init__(self, code):
        super().__init__(f"{code} Client Error")
        self.response = mock.Mock(status_code=code, headers={})


class Api:
    """Dataset API whose calls fail with the given codes first."""
    def __init__(self, status=(), version=()):
        self.fail = {"status": list(status), "version": list(version)}
        self.calls = []

    def _do(self, name):
        self.calls.append(name)
        if self.fail.get(name):
            raise HTTPErr(self.fail[name].pop(0))
        return "ready"

    def dataset_status(self, ref): return self._do("status")
    def dataset_create_version(self, d, **k): return self._do("version")
    def dataset_create_new(self, d, **k): return self._do("new")


class Publish(unittest.TestCase):
    def publish(self, api):
        with tempfile.TemporaryDirectory() as d, mock.patch("time.sleep"), \
                mock.patch.object(S, "ROOT", d), mock.patch.object(S, "BEST", os.path.join(d, "best.csv")):
            open(S.BEST, "w").close()
            S.publish_state(api, "u", 1)

    def test_rate_limit_is_retried_not_turned_into_a_new_dataset(self):
        api = Api(status=[429], version=[429, 429])
        self.publish(api)
        self.assertEqual(api.calls.count("version"), 3)
        self.assertNotIn("new", api.calls)

    def test_missing_dataset_is_created(self):
        api = Api(status=[404])
        self.publish(api)
        self.assertIn("new", api.calls)
        self.assertNotIn("version", api.calls)

    def test_other_errors_surface(self):
        with self.assertRaises(HTTPErr):
            self.publish(Api(version=[500]))


class Harvest(unittest.TestCase):
    P = {"a": dict(start=[2, 3], targets=[5], limit=100, registers=48)}
    GOOD = [["+", 0, 1, 2]]

    def run_with(self, cell, fail=()):
        class K:
            last_run_time = None
            ref = "x/y"
        fail = list(fail)

        def out(ref, path, quiet=True):
            if fail:
                raise HTTPErr(fail.pop(0))
            with open(os.path.join(path, "s.csv"), "w") as f:
                f.write('id,program\na,"%s"\n' % cell.replace('"', '""'))
        api = mock.Mock(kernels_list=lambda **k: [K], kernels_output=out, dataset_list=lambda **k: [])
        with tempfile.TemporaryDirectory() as d, mock.patch("time.sleep"), mock.patch.object(H, "ROOT", d):
            best = os.path.join(d, "best.csv")
            write_submission(best, {"a": self.GOOD * 2}, ["a"])
            H.harvest(api, self.P, best, pages=1, log=lambda *a: None)
            return load_submission(best)["a"]

    def test_malformed_cells_are_skipped(self):
        for cell in ("NaN", "3.5", "[]", "{}", "[[1,0,1,2]]", "[[[],0,1,2]]", '["+"]'):
            with self.subTest(cell):
                self.assertEqual(len(self.run_with(cell)), 2)

    def test_shorter_program_is_taken_after_rate_limit(self):
        self.assertEqual(self.run_with('[["+",0,1,2]]', fail=[429]), self.GOOD)

    def test_shorter_program_from_a_public_dataset(self):
        D = mock.Mock(ref="x/santa-2026-programs", title="t", last_updated=None, total_bytes=1)

        def dl(ref, path, unzip, quiet):
            write_submission(os.path.join(path, "p.csv"), {"a": self.GOOD}, ["a"])
        api = mock.Mock(kernels_list=lambda **k: [], dataset_list=lambda search, sort_by, page: [D] if page == 1 else [],
                        dataset_download_files=dl)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(H, "ROOT", d):
            best = os.path.join(d, "best.csv")
            write_submission(best, {"a": self.GOOD * 2}, ["a"])
            self.assertEqual(H.harvest(api, self.P, best, pages=4, log=lambda *a: None), (1, 1))


class Due(unittest.TestCase):
    def test_cloud_tick_always_harvests(self):
        for h in range(24):
            for m in (0, 29, 56):
                now = dt.datetime(2026, 12, 22, h, m)
                self.assertTrue(S.harvest_due({"stateless": True}, 3, now))
        self.assertFalse(S.harvest_due({"stateless": True}, 0, now))

    def test_local_loop_keeps_interval(self):
        now = dt.datetime(2026, 12, 22, 5, tzinfo=dt.timezone.utc)
        self.assertFalse(S.harvest_due({"last_harvest": now.timestamp() - 3600}, 3, now))
        self.assertTrue(S.harvest_due({"last_harvest": now.timestamp() - 4 * 3600}, 3, now))


if __name__ == "__main__":
    unittest.main()
