import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
LEDGER_SCRIPT = REPO_ROOT / "skills" / "source-anchor" / "scripts" / "anchor_ledger.py"
SKILL_MD = REPO_ROOT / "skills" / "source-anchor" / "SKILL.md"
AGENTS_MD = REPO_ROOT / "rules" / "AGENTS.md"
PLUGIN_JSON = REPO_ROOT / "plugin.json"
PACKAGE_JSON = REPO_ROOT / "package.json"


class SourceAnchorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = Path(tempfile.mkdtemp(prefix="source-anchor-test-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _run_ledger(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(LEDGER_SCRIPT), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    def test_ledger_lifecycle_and_immutability_guards(self) -> None:
        ledger = self.tmpdir / "anchor_ledger.json"

        res = self._run_ledger("init", "--topic", "核心主题：以用户提交为准", "--ledger", str(ledger))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertTrue(ledger.exists())
        self.assertTrue(ledger.with_suffix(".md").exists())

        res = self._run_ledger(
            "add", "--ledger", str(ledger), "--tier", "USER-ANCHOR", "--content", "不可篡改的用户需求"
        )
        self.assertEqual(res.returncode, 0, res.stderr)

        res = self._run_ledger(
            "add",
            "--ledger",
            str(ledger),
            "--tier",
            "WEB-UNVERIFIED",
            "--source",
            "comment-section",
            "--synthetic-risk",
            "suspected-ai-image",
            "--content",
            "评论区未经证实的配图",
        )
        self.assertEqual(res.returncode, 0, res.stderr)

        res = self._run_ledger(
            "add", "--ledger", str(ledger), "--tier", "AI-HYPOTHESIS", "--content", "模型猜测的补充细节"
        )
        self.assertEqual(res.returncode, 0, res.stderr)

        # Must block silent overwrite of USER-ANCHOR
        blocked = self._run_ledger("update", "--ledger", str(ledger), "--id", "A001", "--content", "静默篡改")
        self.assertEqual(blocked.returncode, 2)

        # Must allow explicit user-confirmed revision
        confirmed = self._run_ledger(
            "update",
            "--ledger",
            str(ledger),
            "--id",
            "A001",
            "--content",
            "用户明确修订后的需求",
            "--user-confirmed-revision",
        )
        self.assertEqual(confirmed.returncode, 0, confirmed.stderr)

        # Must block promotion to VERIFIED-TOOL without --evidence
        no_ev = self._run_ledger("update", "--ledger", str(ledger), "--id", "A003", "--tier", "VERIFIED-TOOL")
        self.assertEqual(no_ev.returncode, 2)

        # Must allow promotion with --evidence
        with_ev = self._run_ledger(
            "update",
            "--ledger",
            str(ledger),
            "--id",
            "A003",
            "--tier",
            "VERIFIED-TOOL",
            "--evidence",
            "verified-by-unit-test",
        )
        self.assertEqual(with_ev.returncode, 0, with_ev.stderr)

        show_res = self._run_ledger("show", "--ledger", str(ledger), "--tier", "USER-ANCHOR")
        self.assertEqual(show_res.returncode, 0, show_res.stderr)
        show_data = json.loads(show_res.stdout)
        self.assertEqual(len(show_data["entries"]), 1)
        self.assertEqual(show_data["entries"][0]["content"], "用户明确修订后的需求")

        audit_res = self._run_ledger("audit", "--ledger", str(ledger))
        self.assertEqual(audit_res.returncode, 0, audit_res.stderr)
        audit_data = json.loads(audit_res.stdout)
        self.assertEqual(audit_data["counts"]["USER-ANCHOR"], 1)
        self.assertEqual(audit_data["counts"]["VERIFIED-TOOL"], 1)
        self.assertEqual(audit_data["counts"]["WEB-UNVERIFIED"], 1)
        self.assertEqual(audit_data["unverified_or_hypothesis_count"], 1)

    def test_dsh_and_antigravity_manifest_constraints(self) -> None:
        skill_text = SKILL_MD.read_text(encoding="utf-8")
        self.assertTrue(skill_text.startswith("---\n"))
        m = re.search(r"^name:\s*(.+)$", skill_text, re.MULTILINE)
        self.assertIsNotNone(m)
        assert m is not None
        self.assertRegex(m.group(1).strip(), r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

        # Verify DSH description catalog cap (500 chars default in dsh-tool-skill)
        desc_match = re.search(r"description:\s*>-\s*\n((?:\s+.+\n)+)", skill_text)
        self.assertIsNotNone(desc_match)
        assert desc_match is not None
        desc = " ".join(line.strip() for line in desc_match.group(1).splitlines())
        self.assertGreater(len(desc), 20)
        self.assertLessEqual(len(desc), 500)

        # Verify no unsupported camelCase invocation keys for DSH
        self.assertNotIn("disableModelInvocation:", skill_text)
        self.assertNotIn("userInvocable:", skill_text)

        # Verify AGENTS.md has no YAML frontmatter and no closing system-reminder tag
        agents_text = AGENTS_MD.read_text(encoding="utf-8")
        self.assertFalse(agents_text.startswith("---"))
        self.assertNotIn("</system-reminder>", agents_text)
        self.assertLess(len(agents_text.encode("utf-8")), 24000)

        # Verify Antigravity plugin.json allowed top-level keys only
        plugin_data = json.loads(PLUGIN_JSON.read_text(encoding="utf-8"))
        allowed_keys = {
            "name",
            "description",
            "logo",
            "suggestedPrompts",
            "displayName",
            "version",
            "author",
            "homepage",
            "repository",
            "disabled",
        }
        self.assertTrue(set(plugin_data.keys()).issubset(allowed_keys))

        pkg_data = json.loads(PACKAGE_JSON.read_text(encoding="utf-8"))
        self.assertEqual(pkg_data["type"], "module")

    def test_dsh_cordis_provider_js(self) -> None:
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js not available on this platform")

        js_url = (REPO_ROOT / "lib" / "index.js").as_uri()
        script = f"""
import assert from "node:assert/strict";
import {{ name, inject, apply }} from {json.dumps(js_url)};

assert.equal(name, "source-anchor");
assert.deepEqual(inject, ["skills"]);

let registeredFactory = null;
const mockCtx = {{
  skills: {{
    registerProvider(factory) {{
      registeredFactory = factory;
      return () => {{}};
    }},
  }},
}};
apply(mockCtx);
assert.equal(typeof registeredFactory, "function");

const provider = registeredFactory({{ signal: new AbortController().signal, invalidate() {{}} }});
assert.equal(provider.name, "source-anchor");

const list = await provider.list({{}});
assert.equal(list.length, 1);
assert.equal(list[0].name, "source-anchor");
assert.ok(list[0].description.length > 20 && list[0].description.length <= 500);
assert.equal(list[0].invocation.modelInvocable, true);
assert.equal(list[0].invocation.userInvocable, true);

const def = await provider.get(list[0], {{}});
assert.equal(def.name, "source-anchor");
assert.ok(!def.content.startsWith("---"), "frontmatter should be stripped from loaded content");
assert.ok(def.content.includes("# Source Anchor Protocol"));
console.log("DSH provider check OK");
"""
        res = subprocess.run(
            [node, "--input-type=module", "-e", script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
        self.assertIn("DSH provider check OK", res.stdout)

    def test_powershell_installer_preserves_existing_agents_md(self) -> None:
        pwsh = shutil.which("powershell") or shutil.which("pwsh")
        if not pwsh:
            self.skipTest("PowerShell not available on this platform")

        fake_home = self.tmpdir / "fake_home"
        dsh_dir = fake_home / ".dsh"
        dsh_dir.mkdir(parents=True)
        existing_agents = dsh_dir / "AGENTS.md"
        existing_agents.write_text("# My Existing Rule\nKeep this intact.\n", encoding="utf-8")

        install_script = REPO_ROOT / "scripts" / "install.ps1"
        res = subprocess.run(
            [
                pwsh,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(install_script),
                "-Target",
                "all",
                "-HomeDir",
                str(fake_home),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
        self.assertTrue((fake_home / ".dsh" / "skills" / "source-anchor" / "SKILL.md").exists())
        self.assertTrue((fake_home / ".gemini" / "config" / "plugins" / "source-anchor" / "plugin.json").exists())
        self.assertTrue((fake_home / ".claude" / "skills" / "source-anchor" / "SKILL.md").exists())
        self.assertTrue((fake_home / ".agents" / "skills" / "source-anchor" / "SKILL.md").exists())

        merged = existing_agents.read_text(encoding="utf-8")
        self.assertIn("Keep this intact.", merged)
        self.assertIn("<!-- source-anchor:start -->", merged)

        # Idempotent re-install must not duplicate marker block
        res2 = subprocess.run(
            [
                pwsh,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(install_script),
                "-Target",
                "dsh",
                "-HomeDir",
                str(fake_home),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(res2.returncode, 0, res2.stderr + res2.stdout)
        merged2 = existing_agents.read_text(encoding="utf-8")
        self.assertEqual(merged2.count("<!-- source-anchor:start -->"), 1)

        # Comma-separated string via -File must work cleanly (e.g., -Target dsh,antigravity)
        comma_res = subprocess.run(
            [
                pwsh,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(install_script),
                "-Target",
                "dsh,antigravity",
                "-HomeDir",
                str(fake_home),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(comma_res.returncode, 0, comma_res.stderr + comma_res.stdout)
        self.assertTrue((fake_home / ".dsh" / "skills" / "source-anchor" / "SKILL.md").exists())
        self.assertTrue((fake_home / ".gemini" / "config" / "plugins" / "source-anchor" / "plugin.json").exists())

        # Custom -DshHome should override default ~/.dsh location
        custom_dsh_home = self.tmpdir / "custom_dsh_home"
        dsh_res = subprocess.run(
            [
                pwsh,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(install_script),
                "-Target",
                "dsh",
                "-DshHome",
                str(custom_dsh_home),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(dsh_res.returncode, 0, dsh_res.stderr + dsh_res.stdout)
        self.assertTrue((custom_dsh_home / "skills" / "source-anchor" / "SKILL.md").exists())
        self.assertTrue((custom_dsh_home / "AGENTS.md").exists())

        # Uninstall must preserve existing user rules
        uninst = subprocess.run(
            [
                pwsh,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(install_script),
                "-Target",
                "all",
                "-HomeDir",
                str(fake_home),
                "-Uninstall",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(uninst.returncode, 0, uninst.stderr + uninst.stdout)
        self.assertFalse((fake_home / ".dsh" / "skills" / "source-anchor").exists())
        self.assertFalse((fake_home / ".gemini" / "config" / "plugins" / "source-anchor").exists())
        final_agents = existing_agents.read_text(encoding="utf-8")
        self.assertIn("Keep this intact.", final_agents)
        self.assertNotIn("<!-- source-anchor:start -->", final_agents)


if __name__ == "__main__":
    unittest.main()
