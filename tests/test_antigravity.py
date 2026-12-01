#!/usr/bin/env python3
"""Antigravity 适配单测 —— 全部在临时目录仿真，绝不触碰真实 ~/.gemini/config。

运行：
  python tests/test_antigravity.py
"""

import contextlib
import io
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

SKILL = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))

import install as installer  # noqa: E402
from utils import platform_utils as pu  # noqa: E402

_CLEAN_ENV = ("CLAUDE_CODE", "OPENCLAW_AGENT_ID", "COWORK_AGENT_ID",
              "CLAUDE_WEB_SESSION", "MCP_SERVER_NAME")


class _FakeHome(unittest.TestCase):
    """把 Path.home() 指到临时目录，并剥掉会影响检测的环境变量。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = pathlib.Path(self._tmp.name)
        self._saved_env = {}
        for k in list(os.environ):
            if k in _CLEAN_ENV or k.upper().startswith(("ANTIGRAVITY_", "AGY_")):
                self._saved_env[k] = os.environ.pop(k)
        self._home_patch = mock.patch.object(pathlib.Path, "home", return_value=self.home)
        self._home_patch.start()

    def tearDown(self):
        self._home_patch.stop()
        os.environ.update(self._saved_env)
        self._tmp.cleanup()

    def make(self, rel: str) -> pathlib.Path:
        p = self.home / rel
        p.mkdir(parents=True, exist_ok=True)
        return p


class DetectTest(_FakeHome):

    def test_only_antigravity_dir(self):
        self.make(".gemini/config")
        self.assertEqual(pu.detect_agent_env(), "antigravity")
        self.assertEqual(pu.get_agent_config_dir(), self.home / ".gemini" / "config")
        self.assertEqual(pu.get_antigravity_config_dir(), self.home / ".gemini" / "config")
        self.assertEqual(pu.detect_all_agent_envs(), ["antigravity"])

    def test_antigravity_data_dir_without_config(self):
        self.make(".gemini/antigravity")
        self.assertEqual(pu.detect_agent_env(), "antigravity")
        self.assertEqual(pu.get_antigravity_config_dir(), self.home / ".gemini" / "config")

    def test_mixed_with_claude(self):
        self.make(".claude")
        self.make(".gemini/config")
        self.assertEqual(pu.detect_agent_env(), "multiple")
        self.assertEqual(pu.detect_all_agent_envs(), ["claude-code", "antigravity"])

    def test_antigravity_env_var(self):
        os.environ["ANTIGRAVITY_SESSION_ID"] = "abc"
        self.assertEqual(pu.detect_agent_env(), "antigravity")
        self.assertEqual(pu.get_antigravity_config_dir(), self.home / ".gemini" / "config")

    def test_config_dir_override(self):
        override = self.home / "custom-agy"
        os.environ["AGY_CONFIG_DIR"] = str(override)
        self.assertEqual(pu.get_antigravity_config_dir(), override)

    def test_no_env(self):
        self.assertEqual(pu.detect_agent_env(), "unknown")
        self.assertIsNone(pu.get_antigravity_config_dir())
        self.assertEqual(pu.detect_all_agent_envs(), [])


class WriteConfigTest(_FakeHome):

    def setUp(self):
        super().setUp()
        self.cfg_dir = self.make(".gemini/config")
        self.path = self.cfg_dir / "mcp_config.json"
        self.original = {
            "mcpServers": {
                "hiveterm": {"serverUrl": "http://localhost:57412/mcp"},
                "nowledge-mem": {"url": "http://127.0.0.1:14242/mcp"},
            }
        }
        self.path.write_text(json.dumps(self.original), encoding="utf-8")

    def test_merge_preserves_other_servers_and_uses_url(self):
        cfg = installer.gen_antigravity_config("TESTKEY123456", "root")
        path, backup = installer.write_antigravity_config(cfg)
        self.assertEqual(path, self.path)
        self.assertIsNotNone(backup)
        self.assertEqual(json.loads(backup.read_text(encoding="utf-8")), self.original)

        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(set(data["mcpServers"]),
                         {"hiveterm", "nowledge-mem", "sorftime"})
        entry = data["mcpServers"]["sorftime"]
        self.assertEqual(entry, {"url": "https://mcp.sorftime.com?key=TESTKEY123456"})
        self.assertNotIn("httpUrl", entry)
        self.assertNotIn("baseUrl", entry)
        self.assertNotIn("/sse", entry["url"])

    def test_platform_endpoint_and_server_name(self):
        cfg = installer.gen_antigravity_config("K" * 24, "amazon")
        installer.write_antigravity_config(cfg)
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(data["mcpServers"]["sorftime-amazon"]["url"],
                         "https://mcp.sorftime.com/amazon?key=" + "K" * 24)

    def test_invalid_json_aborts_untouched(self):
        self.path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            installer.write_antigravity_config(installer.gen_antigravity_config("K" * 20))
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{not json")

    def test_dry_run_writes_nothing(self):
        before = self.path.read_text(encoding="utf-8")
        path, backup = installer.write_antigravity_config(
            installer.gen_antigravity_config("K" * 20), dry_run=True)
        self.assertIsNone(backup)
        self.assertEqual(self.path.read_text(encoding="utf-8"), before)
        self.assertEqual(sorted(p.name for p in self.cfg_dir.iterdir()),
                         ["mcp_config.json"])

    def test_creates_file_when_missing(self):
        self.path.unlink()
        path, backup = installer.write_antigravity_config(
            installer.gen_antigravity_config("K" * 20))
        self.assertIsNone(backup)
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertIn("sorftime", data["mcpServers"])

    def test_printed_snippet_masks_key(self):
        secret = "SECRETKEY0123456789"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            installer.print_antigravity_config(
                secret, config_dir=str(self.cfg_dir), write=False)
        out = buf.getvalue()
        self.assertNotIn(secret, out)
        self.assertIn("SECR****6789", out)
        self.assertIn("agy mcp add sorftime", out)


class MaskTest(unittest.TestCase):

    def test_mask_short_and_long(self):
        self.assertEqual(installer.mask_key("short"), "****")
        self.assertEqual(installer.mask_key("ABCDEFGHIJKL"), "ABCD****IJKL")

    def test_mask_url(self):
        self.assertEqual(
            installer.mask_url("https://mcp.sorftime.com?key=ABCDEFGHIJKL"),
            "https://mcp.sorftime.com?key=ABCD****IJKL")


if __name__ == "__main__":
    unittest.main(verbosity=2)
