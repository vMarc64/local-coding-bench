"""Docker helpers. Containers run model-written code with no network, memory and CPU limits.

No host environment variable is ever passed to a container. Works with a local or a remote daemon
(DOCKER_HOST), because nothing is bind-mounted: files are copied in and out.
"""
import json
import subprocess
import tempfile
import uuid
from pathlib import Path

LABEL = "lcb=1"
MEMORY = "2g"
CPUS = "2"


def docker(args, timeout=600, check=True):
    r = subprocess.run(["docker", *args], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout)
    if check and r.returncode:
        raise RuntimeError(f"docker {' '.join(args[:3])} failed: {r.stderr.strip()[-1500:]}")
    return r


def build(tag, context, dockerfile=None, target=None):
    """Build the image once. Remove it (`docker rmi`) to force a rebuild."""
    if docker(["image", "inspect", tag], check=False).returncode == 0:
        return tag
    args = ["build", "-q", "-t", tag, "--label", LABEL]
    if dockerfile:
        args += ["-f", str(dockerfile)]
    if target:
        args += ["--target", target]
    docker([*args, str(context)], timeout=2400)
    return tag


def _limits():
    return ["--network", "none", "--memory", MEMORY, "--memory-swap", MEMORY, "--cpus", CPUS,
            "--pids-limit", "512"]


def start_sandbox(tag):
    """Idle container the agent reaches with `docker exec`."""
    name = f"lcb-agent-{uuid.uuid4().hex[:8]}"
    docker(["run", "-d", "--name", name, "--label", LABEL, *_limits(), tag, "sleep", "infinity"])
    return name


def remove(name):
    docker(["rm", "-f", name], check=False)


def cleanup():
    ids = docker(["ps", "-aq", "--filter", f"label={LABEL}"], check=False).stdout.split()
    for i in ids:
        remove(i)
    return ids


def verify(tag, worktree, artifacts, mount, command, timeout=900):
    """Copy the agent's files into a fresh verifier, run `command`, read reward.txt and ctrf.json."""
    name = f"lcb-verify-{uuid.uuid4().hex[:8]}"
    with tempfile.TemporaryDirectory(prefix="lcb-verify-") as tmp:
        incoming, outgoing = Path(tmp) / "in", Path(tmp) / "out"
        incoming.mkdir()
        outgoing.mkdir()
        _copy_artifacts(Path(worktree), incoming, artifacts)
        script = f"mkdir -p {mount} && cp -a /incoming/. {mount}/ && {command}"
        try:
            docker(["create", "--name", name, "--label", LABEL, *_limits(), tag, "bash", "-c", script])
            docker(["cp", f"{incoming}/.", f"{name}:/incoming"])
            r = docker(["start", "-a", name], timeout=timeout, check=False)
            docker(["cp", f"{name}:/logs/verifier/.", str(outgoing)], check=False)
        finally:
            remove(name)
        total = passed = 0
        failures = []
        report = outgoing / "ctrf.json"
        if report.exists():
            results = json.loads(report.read_text(encoding="utf-8"))["results"]
            total, passed = results["summary"]["tests"], results["summary"]["passed"]
            failures = [t["name"] for t in results["tests"] if t["status"] != "passed"]
        reward = outgoing / "reward.txt"
        success = reward.exists() and reward.read_text().strip() == "1" and total > 0
        return {"passed": passed, "total": total, "success": success, "failures": failures,
                "log": (r.stdout[-3000:] + r.stderr[-2000:])}


def _copy_artifacts(worktree, incoming, artifacts):
    import shutil

    for a in artifacts:
        src = worktree / a
        if a == ".":
            shutil.copytree(src, incoming, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git"))
        elif src.is_dir():
            shutil.copytree(src, incoming / a)
        elif src.exists():
            (incoming / a).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, incoming / a)
