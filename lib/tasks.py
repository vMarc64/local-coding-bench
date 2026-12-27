"""The three coding tasks: build the starting project, the prompt, the containers and the verdict.

Third-party code is never stored here: it is downloaded from its public source, at a pinned commit, into the
work folder. `prompt_sha256` checks that the assembled prompt is exactly the one used for the published results.
"""
import hashlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

from . import containers

ROOT = Path(__file__).resolve().parent.parent
TASK_DIR = ROOT / "tasks"

# Appended to the task prompt, as in the original runs.
SUFFIX_NO_SHELL = (
    "\n\nTravaille exclusivement dans cette copie. "
    "Le pilote exécute les tests après tes modifications : indique à la fin les tests que tu proposes "
    "et distingue-les de ceux effectivement exécutés. N’ouvre aucun service, navigateur ou compte. "
    "Utilise les outils de fichiers du harnais. Termine avec un court compte rendu en français.")
SUFFIX_DOCKER = (
    "\n\nN’ouvre aucun navigateur ou compte. Utilise les outils de fichiers du harnais pour lire et modifier le "
    "dépôt, et la seule commande docker exec permise pour lancer le code. Termine avec un court compte rendu "
    "en français.")

GIT_ENV = {"GIT_AUTHOR_NAME": "bench", "GIT_AUTHOR_EMAIL": "bench@example.invalid",
           "GIT_COMMITTER_NAME": "bench", "GIT_COMMITTER_EMAIL": "bench@example.invalid",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TERMINAL_PROMPT": "0"}


def git(args, cwd=None, check=True):
    return subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.eol=lf", "-c", "core.longpaths=true",
                           "-c", "init.defaultBranch=main", *args], cwd=cwd, capture_output=True, check=check,
                          env={**os.environ, **GIT_ENV})


def _clone(cache, url, commit):
    """Bare partial clone, kept in the work folder."""
    repo = cache / (url.rstrip("/").removesuffix(".git").split("github.com/")[-1].replace("/", "__") + ".git")
    if not repo.exists():
        repo.parent.mkdir(parents=True, exist_ok=True)
        git(["clone", "-q", "--bare", "--filter=blob:none", url, str(repo)])
    if git(["-C", str(repo), "cat-file", "-e", f"{commit}^{{commit}}"], check=False).returncode:
        git(["-C", str(repo), "fetch", "-q", "origin", commit])
    return repo


def _export(repo, commit, dest, subfolder=None):
    args = ["-C", str(repo), "archive", "--format=tar", commit, *([subfolder] if subfolder else [])]
    r = git(args, check=False)
    if r.returncode:  # partial clone: fetching the blobs on demand sometimes fails once
        r = git(args)
    dest.mkdir(parents=True, exist_ok=True)
    prefix = subfolder.rstrip("/") + "/" if subfolder else ""
    with tarfile.open(fileobj=io.BytesIO(r.stdout)) as tf:
        for member in tf.getmembers():
            if member.name.startswith(prefix) and member.name != prefix.rstrip("/"):
                member.name = member.name[len(prefix):]
                tf.extract(member, dest, filter="data")


def _download(url, dest):
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(url, headers={"User-Agent": "local-coding-bench"})
        with urllib.request.urlopen(request, timeout=60) as r:
            dest.write_bytes(r.read())
    return dest.read_text(encoding="utf-8").replace("\r\n", "\n")


def _copy(src, dest):
    shutil.copytree(src, dest, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))


def remove(folder):
    """rmtree which also deletes read-only files (git objects on Windows)."""

    def writable(function, path, _):
        os.chmod(path, stat.S_IWRITE)
        function(path)

    if folder.exists():
        shutil.rmtree(folder, **({"onexc": writable} if sys.version_info >= (3, 12) else {"onerror": writable}))


def _fresh(folder):
    remove(folder)
    folder.mkdir(parents=True)
    return folder


class Task:
    tools = "read,edit,write,ls,bash"
    suffix = SUFFIX_DOCKER
    mount = None  # folder of the project inside the agent container
    passes = 3

    @property
    def folder(self):
        return TASK_DIR / self.id

    def prompt(self, cache):
        text = self._prompt(cache).rstrip("\n")
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        if digest != self.prompt_sha256:
            print(f"WARNING {self.id}: the prompt differs from the published one (sha256 {digest}): "
                  "upstream text changed, results are not comparable.", flush=True)
        return text + self.suffix

    def prepare(self, worktree, cache):
        self._files(worktree, cache)
        git(["init", "-q"], cwd=worktree)
        git(["add", "-A"], cwd=worktree)
        git(["commit", "-q", "-m", "start"], cwd=worktree)

    def verify(self, worktree, cache):
        return containers.verify(self.verify_image(cache), worktree, self.artifacts, self.verify_mount,
                                 self.verify_command)


class MiniBug(Task):
    """Ours. A year rollover bug in a 15-line function. Easy: a sanity check."""
    id = "mini-bug"
    tools = "read,edit,write,ls"
    suffix = SUFFIX_NO_SHELL
    time_limit_s = 900
    prompt_sha256 = "8adedd220527017581f7e5622d6056e3b87c523f19f75e90ba8db9e3921c7f0c"
    artifacts = ["."]
    verify_mount = "/work"
    verify_command = "python /verify_pytest.py /work /hidden_tests"

    def _prompt(self, cache):
        return (self.folder / "prompt.md").read_text(encoding="utf-8")

    def _files(self, worktree, cache):
        _copy(self.folder / "repo", worktree)

    def agent_image(self, cache):
        return None

    def verify_image(self, cache):
        context = cache / "contexts" / self.id
        if containers.docker(["image", "inspect", f"lcb-{self.id}-verify:1"], check=False).returncode:
            _fresh(context)
            hidden = context / "hidden"
            _copy(self.folder / "hidden", hidden / "files" / "hidden_check")
            (hidden / "list.txt").write_bytes(b"hidden_check/test_echeances_cache.py\n")
            shutil.copy2(ROOT / "docker" / "verify_pytest.py", context)
        return containers.build(f"lcb-{self.id}-verify:1", context, ROOT / "docker" / "mini-bug.Dockerfile")


class OpenJarvis(Task):
    """SWE-rebench 07-2026, open-jarvis/OpenJarvis#465 (Apache-2.0). Small fix in a real project."""
    id = "pc-swe-openjarvis-465"
    url = "https://github.com/open-jarvis/OpenJarvis.git"
    base_commit = "5270149ea59f5c9eb4be23e4ab3e037a7cab8b31"
    merge_commit = "3398e0c10bc3f3d6c75da5e72198b3639014faeb"
    issue = "https://api.github.com/repos/open-jarvis/OpenJarvis/issues/297"
    hidden_test = "tests/cli/test_agent_cmd.py"
    mount = "/testbed"
    time_limit_s = 3600
    prompt_sha256 = "b444e5921a951544e551676888ef0639bcb94f0b3adbd8703fe41d8fe55a0910"
    artifacts = ["src", "tests"]
    verify_mount = "/testbed"
    verify_command = "python /verify_pytest.py /testbed /hidden_tests"

    def _prompt(self, cache):
        raw = _download(self.issue, cache / "downloads" / "openjarvis-issue-297.json")
        body = json.loads(raw)["body"].replace("\r\n", "\n")
        return (self.folder / "prompt_header.md").read_text(encoding="utf-8") + "\n" + body

    def _files(self, worktree, cache):
        _export(_clone(cache, self.url, self.base_commit), self.base_commit, worktree)
        for f in (self.folder / "overlay").rglob("*"):
            target = worktree / f.relative_to(self.folder / "overlay")
            if f.is_file() and not target.exists():
                shutil.copy2(f, target)

    def _context(self, cache):
        context = cache / "contexts" / self.id
        hidden = context / "hidden"
        if not (hidden / "list.txt").exists():
            _fresh(context)
            repo = _clone(cache, self.url, self.merge_commit)
            target = hidden / "files" / self.hidden_test
            target.parent.mkdir(parents=True)
            target.write_bytes(git(["-C", str(repo), "show", f"{self.merge_commit}:{self.hidden_test}"]).stdout)
            (hidden / "list.txt").write_bytes((self.hidden_test + "\n").encode())
            shutil.copy2(ROOT / "docker" / "verify_pytest.py", context)
        return context

    def agent_image(self, cache):
        return containers.build(f"lcb-{self.id}-agent:1", self._context(cache),
                                ROOT / "docker" / "openjarvis.Dockerfile", "agent")

    def verify_image(self, cache):
        return containers.build(f"lcb-{self.id}-verify:1", self._context(cache),
                                ROOT / "docker" / "openjarvis.Dockerfile", "verify")


class Tb3(Task):
    """Terminal-Bench 3, tasks/bun-sourcemap-leak (Apache-2.0). The task that separates models."""
    id = "tb3-bun-sourcemap-leak"
    url = "https://github.com/harbor-framework/terminal-bench.git"
    commit = "9db2eac3a7f03ade643297cde7f5e21cb5a2d659"
    path = "tasks/bun-sourcemap-leak"
    mount = "/app"
    time_limit_s = 5400
    passes = 5
    prompt_sha256 = "61a32416adcfa87bca10783d58bf8e7e639eb3eeeb642649c29335f5de1989de"
    artifacts = ["package.json", "tsconfig.json", "visibility.json", "scripts", "src"]
    verify_mount = "/app"
    verify_command = "bash /tests/test.sh"

    def _upstream(self, cache):
        dest = cache / "downloads" / "tb3-bun-sourcemap-leak"
        if not (dest / "instruction.md").exists():
            _export(_clone(cache, self.url, self.commit), self.commit, _fresh(dest), self.path)
        return dest

    def _prompt(self, cache):
        text = (self._upstream(cache) / "instruction.md").read_text(encoding="utf-8").replace("\r\n", "\n")
        # Two edits from the upstream instruction: the canary comment and the time limit sentence are removed.
        text = "\n".join(l for l in text.split("\n") if not l.startswith("<!-- harbor-canary"))
        text = text.replace("You have 28800 seconds to complete this task. ", "")
        return (self.folder / "prompt_header.md").read_text(encoding="utf-8") + "\n" + text

    def _files(self, worktree, cache):
        _copy(self._upstream(cache) / "environment", worktree)
        (worktree / "Dockerfile").unlink()
        _copy(self.folder / "overlay", worktree)

    def agent_image(self, cache):
        context = cache / "contexts" / "empty"
        context.mkdir(parents=True, exist_ok=True)
        return containers.build(f"lcb-{self.id}-agent:1", context, ROOT / "docker" / "tb3-agent.Dockerfile")

    def verify_image(self, cache):
        return containers.build(f"lcb-{self.id}-verify:1", self._upstream(cache) / "tests")


TASKS = {t.id: t for t in (MiniBug(), OpenJarvis(), Tb3())}
