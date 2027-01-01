"""What puts a version online: the files that were tested, in place before anyone is told."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import app_info  # noqa: E402

# In place of the gh command: writes down what it is asked, answers with the files of ANSWERS.
GH = '''#!/bin/sh
echo "$*" >> "$FAKE/asked"
case "$1 $2" in
  "run list") n=$(ls "$FAKE" | grep -c '^run_seen'); touch "$FAKE/run_seen$n"; sed -n "$((n + 1))p" "$FAKE/runs" ;;
  "run download") mkdir taken; cp -r "$FAKE/built/." taken/ ;;
  "release view") [ -s "$FAKE/state" ] || { echo "release not found" >&2; exit 1; }; cat "$FAKE/state" ;;
esac
'''
FILES = ("CeleauSlicer-Windows-x64-setup.exe", "CeleauSlicer-macOS-AppleSilicon.dmg", "CeleauSlicer-Linux-x64.tar.gz")


@unittest.skipUnless(sys.platform == "linux" and shutil.which("bash") and shutil.which("git"), "the workflow runs on Linux")
class Publish(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.fake, self.repo = Path(folder.name, "fake"), Path(folder.name, "repo")
        for f in FILES:
            (self.fake / "built" / f).mkdir(parents=True)
            (self.fake / "built" / f / f).write_text(f)
        (self.fake / "gh").write_text(GH)
        (self.fake / "gh").chmod(0o755)
        for name in ("src/app_info.py", "tools/publish.sh", ".github/release-notes.md"):
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / name, self.repo / name)
        for command in (["init", "-q"], ["add", "-A"], ["-c", "user.name=a", "-c", "user.email=nobody", "commit", "-qm", "a"]):
            subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *command], cwd=self.repo, check=True)
        self.commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, check=True, capture_output=True, text=True).stdout.strip()
        self.answers(runs="77", state="open")

    def answers(self, **files):
        for name, text in files.items():
            (self.fake / name).write_text(text + "\n" if text else "")

    def run_it(self, half, tag=f"v{app_info.VERSION}"):
        env = {**os.environ, "PATH": f"{self.fake}:{os.environ['PATH']}", "FAKE": str(self.fake), "GITHUB_REPOSITORY": "someone/slicer", "GITHUB_REF_NAME": tag, "PAUSE": "0"}
        done = subprocess.run(["bash", "tools/publish.sh", half], cwd=self.repo, env=env, capture_output=True, text=True, timeout=60)
        asked = self.fake / "asked"
        return done.returncode, done.stdout + done.stderr, asked.read_text().splitlines() if asked.exists() else []

    def test_the_files_of_the_build_of_this_commit(self):
        code, said, asked = self.run_it("take")
        self.assertEqual(code, 0, said)
        self.assertIn(f"--commit {self.commit} ", asked[0])
        self.assertTrue(asked[1].startswith("run download 77 "))
        self.assertEqual({p.name for p in (self.repo / "release").iterdir()}, {*FILES, "SHA256SUMS.txt"})
        subprocess.run(["sha256sum", "-c", "--quiet", "SHA256SUMS.txt"], cwd=self.repo / "release", check=True)

    def test_waits_for_a_build_that_is_not_finished(self):
        self.answers(runs="wait\nwait\n78")
        code, said, asked = self.run_it("take")
        self.assertEqual((code, said.count("not finished")), (0, 2), said)
        self.assertTrue(asked[-1].startswith("run download 78 "))

    def test_nothing_goes_out_without_a_good_build(self):
        self.answers(runs="none")
        code, said, _asked = self.run_it("take")
        self.assertEqual(code, 1)
        self.assertIn("No Build succeeded", said)
        self.answers(runs="none\n79")
        shutil.rmtree(self.fake / "built" / FILES[1])
        code, said, _asked = self.run_it("take")
        self.assertEqual(code, 1)
        self.assertIn(f"The Build has no {FILES[1]}", said)

    def test_the_tag_must_be_the_version(self):
        code, said, asked = self.run_it("take", tag="v99.0.0")
        self.assertEqual((code, asked), (1, []))
        self.assertIn(app_info.VERSION, said)

    def test_the_files_are_there_before_it_becomes_the_latest(self):
        self.run_it("take")
        code, said, asked = self.run_it("put")
        self.assertEqual(code, 0, said)
        upload, edit = asked[-2:]
        self.assertTrue(upload.startswith("release upload"))
        for f in (*FILES, "SHA256SUMS.txt"):
            self.assertIn(f"release/{f}", upload)
        self.assertIn("--notes-file .github/release-notes.md --prerelease=false --latest", edit)
        self.assertFalse(any(a.startswith("release create") for a in asked))

    def test_a_tag_made_with_git(self):
        self.answers(state="")
        self.run_it("take")
        code, said, asked = self.run_it("put")
        self.assertEqual(code, 0, said)
        self.assertEqual([a.split()[1] for a in asked[-3:]], ["create", "upload", "edit"])
        self.assertIn("--prerelease", asked[-3])

    def test_a_published_version_never_changes(self):
        self.answers(state="closed")
        self.run_it("take")
        code, said, asked = self.run_it("put")
        self.assertEqual(code, 1)
        self.assertIn("never changes", said)
        self.assertTrue(asked[-1].startswith("release view"))


if __name__ == "__main__":
    unittest.main()
