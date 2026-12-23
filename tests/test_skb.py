import os, subprocess, sys, tempfile, unittest
from pathlib import Path

SKB = Path(__file__).resolve().parent.parent / "skb"


class SkbTest(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name).resolve()
        self.bank = self.t / "bank"
        self.env = {**os.environ, "SKB_HOME": str(self.bank), "SKB_CACHE": str(self.t / "cache"),
                    "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null",
                    **{f"GIT_{r}_{k}": v for r in ("AUTHOR", "COMMITTER")
                       for k, v in (("NAME", "t"), ("EMAIL", "t@example.com"))}}
        self.up, self.app = self.t / "up", self.t / "app"
        for r in (self.up, self.app):
            r.mkdir()
            self.git(r, "init", "-q")
        for n in ("one", "two"):
            self.skill(n, "v1")
        self.commit(self.up)
        (self.app / "x").write_text("x")
        self.commit(self.app)
        self.git(self.app, "remote", "add", "origin", "https://user:tok@example.com/Me/App.git")
        self.skb("add", self.up.as_uri(), "fam")

    def skill(self, n, body):
        d = self.up / "skills" / n
        d.mkdir(parents=True, exist_ok=True)
        (d / "SKILL.md").write_text(f"---\nname: {n}\ndescription: does {n}\n---\n{body}\n")

    def git(self, cwd, *a):
        return subprocess.run(["git", *a], cwd=cwd, env=self.env, check=True,
                              capture_output=True, text=True).stdout

    def commit(self, r):
        self.git(r, "add", "-A")
        self.git(r, "commit", "-qm", "c")

    def skb(self, *a, cwd=None, code=0):
        p = subprocess.run([sys.executable, str(SKB), *a], cwd=cwd or self.app, env=self.env,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, code, p.stdout + p.stderr)
        return p.stdout + p.stderr

    def test_load_is_per_worktree_and_invisible_to_git(self):
        wt = self.t / "wt"
        self.git(self.app, "worktree", "add", "-q", str(wt))
        self.skb("load", "fam")
        self.skb("load", "one", cwd=wt)
        self.assertTrue((self.app / ".claude/skills/two/SKILL.md").exists())
        self.assertFalse((wt / ".claude/skills/two").exists())
        self.skb("unload")
        self.assertEqual(self.git(wt, "status", "--porcelain"), "")
        self.assertTrue((wt / ".claude/skills/one/SKILL.md").exists())
        self.skb("unload", cwd=wt)
        self.assertNotIn("skb", (self.app / ".git/info/exclude").read_text())
        self.assertTrue((self.bank / "fam/one/SKILL.md").exists())

    def test_defaults_follow_the_remote_without_credentials(self):
        self.skb("default", "fam/one")
        self.assertNotIn("tok", (self.bank / "bank.json").read_text())
        wt = self.t / "wt"
        self.git(self.app, "worktree", "add", "-q", str(wt))
        self.git(self.app, "remote", "set-url", "origin", "git@example.com:me/app.git")
        self.assertIn("fam/one: loaded", self.skb("load", cwd=wt))

    def test_bare_load_suits_setup_scripts(self):
        self.assertIn("nothing loaded", self.skb("load"))
        self.skb("default", "fam/one", "fam/two")
        self.skb("remove", "fam/one", "--yes")
        out = self.skb("load")
        self.assertIn("skipped, not in the bank: fam/one", out)
        self.assertIn("fam/two: loaded", out)
        self.assertIn("already loaded", self.skb("load"))

    def test_never_replaces_a_projects_own_skill(self):
        own = self.app / ".claude/skills/one"
        own.mkdir(parents=True)
        self.assertIn("already exists", self.skb("load", "one", code=1))
        self.skb("unload")
        self.assertTrue(own.is_dir())

    def test_outdated_and_customized(self):
        mine = self.bank / "fam/one/SKILL.md"
        mine.write_text(mine.read_text() + "my edit\n")
        for n in ("one", "two"):
            self.skill(n, "v2")
        self.commit(self.up)
        out = self.skb("check")
        self.assertIn("fam/one: customized, outdated", out)
        self.assertIn("fam/two: outdated", out)
        self.assertIn("+my edit", self.skb("diff", "one"))
        out = self.skb("update")
        self.assertIn("fam/one: customized, skipped", out)
        self.assertIn("fam/two: updated", out)
        self.assertIn("my edit", mine.read_text())
        self.assertIn("v2", (self.bank / "fam/two/SKILL.md").read_text())
        self.skb("update", "--force", code=1)
        self.skb("update", "--force", "one")
        self.assertIn("v2", mine.read_text())
        self.assertIn("nothing outdated", self.skb("check"))

    def test_add_local_folder(self):
        self.assertIn("left alone: one, two", self.skb("add", str(self.up), "fam"))
        self.skb("add", str(self.up), "mine", "--skill", "two")
        self.assertRegex(self.skb("list"), r"mine/two +local")
        self.assertIn("ambiguous", self.skb("load", "two", code=1))

    def test_sync_between_two_banks(self):
        self.git(self.t, "init", "-q", "--bare", "remote.git")
        url = str(self.t / "remote.git")
        self.assertIn("PRIVATE", self.skb("sync", code=1))
        self.skb("sync", url)
        first = dict(self.env)
        self.env.update(SKB_HOME=str(self.t / "bank2"), SKB_CACHE=str(self.t / "cache2"))
        self.assertIn("cloned", self.skb("sync", url))
        self.assertIn("unchecked", self.skb("list"))
        self.assertIn("nothing outdated", self.skb("check"))
        mine = "fam/one/SKILL.md"
        (self.t / "bank2" / mine).write_text("second\n")
        self.skb("sync")
        self.env = first
        (self.bank / mine).write_text("first\n")
        self.assertIn("could not combine", self.skb("sync", code=1))
        self.assertEqual((self.bank / mine).read_text(), "first\n")
        self.assertEqual(self.git(self.bank, "status", "--porcelain"), "")

    def test_add_picks_up_new_skills_and_remove_asks(self):
        self.skill("three", "v1")
        self.commit(self.up)
        self.assertIn("added fam/three", self.skb("add", self.up.as_uri(), "fam"))
        self.skb("load", "three")
        self.assertIn("--yes", self.skb("remove", "three", code=1))
        self.assertTrue((self.bank / "fam/three").exists())
        self.skb("remove", "three", "--yes")
        self.assertFalse((self.app / ".claude/skills/three").is_symlink())
        self.assertNotIn("fam/three", self.skb("list"))


if __name__ == "__main__":
    unittest.main()
