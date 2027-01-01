"""Apps that skip or use the VPN, and finding a way to the API."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("PYACCESS_DATA_DIR", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import netfix  # noqa: E402
from config_builder import ResolvedHost, build_config  # noqa: E402
from windscribe_api import WindscribeApi  # noqa: E402

HOSTS = [ResolvedHost("a.example.com", "203.0.113.1")]


def config(split=("off", ())):
    return build_config(HOSTS, "u", "p", "log.txt", ["python"], split=split)


def position(rules, test):
    return next(i for i, rule in enumerate(rules) if test(rule))


class Split(unittest.TestCase):
    def test_off_or_empty_changes_nothing(self):
        self.assertEqual(config(), config(("exclude", ())))
        self.assertNotIn("bypass", str(config()))

    def test_chosen_apps_skip_the_vpn_before_udp_is_refused(self):
        made = config(("exclude", ("game.exe",)))
        rules = made["route"]["rules"]
        split = position(rules, lambda r: r.get("outbound") == "bypass")
        self.assertEqual(rules[split]["process_name"], ["game.exe"])
        self.assertGreater(split, position(rules, lambda r: r.get("action") == "hijack-dns"))
        self.assertLess(split, position(rules, lambda r: r.get("network") == "udp"))
        self.assertIn("bypass", [o["tag"] for o in made["outbounds"]])
        self.assertIn("dns-local", [s["tag"] for s in made["dns"]["servers"]])

    def test_only_chosen_apps_leaves_the_apps_own_check_in_the_tunnel(self):
        rules = config(("include", ("firefox",)))["route"]["rules"]
        rule = rules[position(rules, lambda r: r.get("outbound") == "bypass")]
        self.assertEqual(rule["rules"], [{"inbound": ["tun-in"]}, {"process_name": ["firefox"], "invert": True}])


class Way(unittest.TestCase):
    def test_the_way_that_answers_is_kept(self):
        opener = netfix.Opener()
        api = WindscribeApi(opener=opener)
        answers = lambda host, mode, timeout=6.0: 40 if (host, mode) == ("api.totallyacdn.com", "record") else None
        with mock.patch.object(netfix, "handshake", answers):
            api.warm_up()
        self.assertEqual((api.working_domain, opener.route), ("totallyacdn.com", "record"))
        with mock.patch.object(netfix, "first_path") as again:
            api.warm_up()
        again.assert_not_called()

    def test_nothing_answering_leaves_the_old_way(self):
        opener = netfix.Opener()
        api = WindscribeApi(opener=opener)
        with mock.patch.object(netfix, "handshake", lambda *_a, **_k: None):
            api.warm_up()
        self.assertEqual((api.working_domain, opener.route), (None, None))


if __name__ == "__main__":
    unittest.main()
