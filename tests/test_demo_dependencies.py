"""Regression guard for the Remotion demo's transitive semver pin (Issue #24)."""
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "skills/cruisekkk__trading-ledger/demo"


def version_tuple(text):
    return tuple(int(part) for part in text.split("."))


class DemoDependencyTests(unittest.TestCase):
    def test_demo_lockfile_resolves_semver_outside_advisory_ranges(self):
        manifest = json.loads((DEMO / "package.json").read_text(encoding="utf-8"))
        lock = json.loads((DEMO / "package-lock.json").read_text(encoding="utf-8"))
        packages = lock["packages"]
        overrides = manifest["overrides"]
        # @remotion/cli, @remotion/studio and @remotion/studio-server pin an
        # affected exact semver in their manifests; the scoped overrides replace
        # only the copies below Remotion and leave unrelated tooling alone.
        for name in ("@remotion/cli", "@remotion/studio", "@remotion/studio-server"):
            self.assertGreaterEqual(version_tuple(overrides[name]["semver"]), (7, 8, 6), name)
        self.assertGreaterEqual(version_tuple(packages["node_modules/@remotion/cli"]["version"]), (4, 0, 550))
        semver_entries = {path: entry["version"] for path, entry in packages.items()
                          if path.endswith("node_modules/semver")}
        self.assertIn("node_modules/semver", semver_entries)
        for path, version in semver_entries.items():
            parsed = version_tuple(version)
            affected = (parsed < (5, 7, 3) or (6, 0, 0) <= parsed < (6, 3, 2)
                        or (7, 0, 0) <= parsed < (7, 8, 6))
            self.assertFalse(affected, f"{path} resolves affected semver {version}")
        self.assertEqual(semver_entries["node_modules/semver"], "7.8.6")
        # Every Remotion package must stay on one release train.
        remotion_versions = {entry["version"] for path, entry in packages.items()
                             if path.startswith("node_modules/@remotion/") or path == "node_modules/remotion"}
        self.assertEqual(remotion_versions, {"4.0.550"})


if __name__ == "__main__":
    unittest.main()
