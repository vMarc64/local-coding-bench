"""Docker relay: the agent runs on the host, its code runs in a container with no network.

Nothing is bind-mounted, so this also works with a remote daemon (DOCKER_HOST). The runner puts a `docker`
command in front of the agent's PATH which goes through this file:

  1. before each `docker exec`, files changed in the work tree are copied into the container;
  2. the agent's command runs unchanged in the container;
  3. afterwards, files the command wrote in the project folder come back to the work tree.

Only `docker exec` (and `docker cp`) on the trial's own container is allowed: the agent can neither start,
remove nor target another container. No host environment variable enters the container.

Variables set by the runner: BANC_CONTENEUR (container name, also named in the task prompts), BANC_WORKTREE,
BANC_MONTAGE (folder inside the container), BANC_RELAIS_ETAT (state file), BANC_DOCKER_REEL (real docker).
"""
from __future__ import annotations

import io
import json
import os
import shlex
import subprocess
import sys
import tarfile
import time
from pathlib import Path

EXCLUS_DOSSIERS = {".git", ".banc_cache", "node_modules", "__pycache__", ".pytest_cache", ".venv", ".mypy_cache",
                   ".ruff_cache"}
REPERE = "/tmp/.banc_repere"
TAILLE_MAX_RETOUR = 50 * 1024 * 1024


def _docker_reel() -> str:
    return os.environ.get("BANC_DOCKER_REEL") or "docker"


def _env_docker() -> dict:
    """Host environment for the docker client, without the runner variables. BANC_ENV_HOTE gives back the
    variables an agent got changed (its home folder); the proxy of the network watch is not for docker either."""
    env = dict(os.environ)
    if host := env.get("BANC_ENV_HOTE"):
        for k in list(env):
            if k.upper() in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY"):
                env.pop(k)
        for k, v in json.loads(host).items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = v
    for k in list(env):
        if k.startswith("BANC_"):
            env.pop(k)
    return env


def _parcourir(wt: Path) -> dict[str, list[int]]:
    vus: dict[str, list[int]] = {}
    for racine, dossiers, fichiers in os.walk(wt):
        dossiers[:] = [d for d in dossiers if d not in EXCLUS_DOSSIERS]
        for f in fichiers:
            p = Path(racine) / f
            try:
                st = p.stat()
            except OSError:
                continue
            vus[p.relative_to(wt).as_posix()] = [st.st_mtime_ns, st.st_size]
    return vus


def _executables(wt: Path) -> set[str]:
    r = subprocess.run(["git", "ls-files", "-s"], cwd=wt, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return {l.split("\t", 1)[1] for l in r.stdout.splitlines() if l.startswith("100755")}


class Relais:
    def __init__(self, conteneur: str, wt: Path, montage: str, etat: Path):
        self.conteneur, self.wt, self.montage, self.fichier_etat = conteneur, Path(wt), montage.rstrip("/"), etat

    # State: {path: [mtime_ns, size]} of what the container already has.
    def _lire(self) -> dict:
        try:
            return json.loads(self.fichier_etat.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"fichiers": {}, "executables": None}

    def _ecrire(self, etat: dict) -> None:
        tmp = self.fichier_etat.with_suffix(".tmp")
        tmp.write_text(json.dumps(etat), encoding="utf-8")
        os.replace(tmp, self.fichier_etat)

    def _docker(self, args: list[str], entree: bytes | None = None, timeout: int = 600) -> subprocess.CompletedProcess:
        return subprocess.run([_docker_reel(), *args], input=entree, capture_output=True, timeout=timeout,
                              env=_env_docker())

    def pousser(self) -> dict:
        """Copy work tree changes into the container, then set the time marker."""
        etat = self._lire()
        if etat.get("executables") is None:
            etat["executables"] = sorted(_executables(self.wt))
        execs = set(etat["executables"])
        anciens: dict = etat["fichiers"]
        actuels = _parcourir(self.wt)
        changes = [c for c, v in actuels.items() if anciens.get(c) != v]
        supprimes = [c for c in anciens if c not in actuels]
        tampon = io.BytesIO()
        with tarfile.open(fileobj=tampon, mode="w") as tf:
            for c in changes:
                info = tf.gettarinfo(str(self.wt / c), arcname=c)
                info.mode = 0o755 if c in execs else 0o644
                info.uid = info.gid = 0
                info.uname = info.gname = "root"
                with open(self.wt / c, "rb") as f:
                    tf.addfile(info, f)
        suppr = " ".join(shlex.quote(s) for s in supprimes)
        script = (f"mkdir -p {shlex.quote(self.montage)} && cd {shlex.quote(self.montage)} && tar -xf - "
                  f"&& {'rm -f -- ' + suppr + ' && ' if supprimes else ''}touch {REPERE}")
        r = self._docker(["exec", "-i", self.conteneur, "sh", "-c", script], entree=tampon.getvalue())
        if r.returncode:
            raise RuntimeError(f"relay: cannot copy into the container: {r.stderr.decode(errors='replace')[-800:]}")
        etat["fichiers"] = actuels
        self._ecrire(etat)
        return {"envoyes": len(changes), "supprimes": len(supprimes), "octets": len(tampon.getvalue())}

    def tirer(self) -> dict:
        """Bring back files written in the container since the marker (excluded folders aside)."""
        exclus = " ".join(f"-not -path '*/{d}/*'" for d in sorted(EXCLUS_DOSSIERS))
        script = (f"cd {shlex.quote(self.montage)} 2>/dev/null || exit 0; [ -e {REPERE} ] || exit 0; "
                  f"find . -type f -newer {REPERE} {exclus} -print0 | tar -cf - --null -T - 2>/dev/null")
        r = self._docker(["exec", self.conteneur, "sh", "-c", script])
        donnees = r.stdout
        if not donnees or len(donnees) > TAILLE_MAX_RETOUR:
            return {"rapatries": 0, "trop_gros": len(donnees) > TAILLE_MAX_RETOUR}
        n = 0
        with tarfile.open(fileobj=io.BytesIO(donnees)) as tf:
            membres = [m for m in tf.getmembers() if m.isfile()]
            tf.extractall(self.wt, members=membres, filter="data")
            n = len(membres)
        etat = self._lire()
        etat["fichiers"] = _parcourir(self.wt)   # what came from the container is not sent back
        self._ecrire(etat)
        return {"rapatries": n}


class _Verrou:
    """One transfer at a time per trial (an agent may run two commands in parallel)."""

    def __init__(self, chemin: Path):
        self.chemin = chemin

    def __enter__(self):
        for _ in range(1200):
            try:
                self.fd = os.open(self.chemin, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                return self
            except FileExistsError:
                time.sleep(0.25)
        raise TimeoutError("relay: lock held for 5 minutes")

    def __exit__(self, *exc):
        os.close(self.fd)
        os.unlink(self.chemin)


def _cible(args: list[str]) -> bool:
    """True if the arguments target the trial container."""
    nom = os.environ["BANC_CONTENEUR"]
    return any(a == nom or a.startswith(nom + ":") for a in args)


ENV_GIT_BASH = {"MSYS_NO_PATHCONV": "1", "MSYS2_ARG_CONV_EXCL": "*"}


def _defaire_msys(args: list[str]) -> list[str]:
    """Undo Git Bash rewriting "/testbed" into "C:/Program Files/Git/testbed" for native programs."""
    prefixes = []
    for p in (os.environ.get("EXEPATH"), r"C:\Program Files\Git"):
        if p:
            prefixes += [str(Path(p).parent if Path(p).name.lower() == "bin" else p).replace("\\", "/") + "/"]
    out = []
    for a in args:
        for pre in prefixes:
            if a.replace("\\", "/").lower().startswith(pre.lower()):
                a = "/" + a.replace("\\", "/")[len(pre):]
                break
        out.append(a)
    return out


def main(args: list[str]) -> int:
    args = _defaire_msys(args)
    nom = os.environ.get("BANC_CONTENEUR")
    if not nom or not args or args[0] not in ("exec", "cp") or not _cible(args[1:]):
        print(f"banc : seule la commande « docker exec … {nom or '$BANC_CONTENEUR'} … » est permise dans cet essai.",
              file=sys.stderr)
        return 126
    relais = Relais(nom, Path(os.environ["BANC_WORKTREE"]), os.environ["BANC_MONTAGE"],
                    Path(os.environ["BANC_RELAIS_ETAT"]))
    with _Verrou(Path(os.environ["BANC_RELAIS_ETAT"] + ".verrou")):
        relais.pousser()
    rc = subprocess.run([_docker_reel(), *args], env=_env_docker()).returncode
    with _Verrou(Path(os.environ["BANC_RELAIS_ETAT"] + ".verrou")):
        relais.tirer()
    return rc


def installer_commande(dossier: Path, python: str) -> Path:
    """Write `docker` (sh) and `docker.cmd` shims in `dossier`, to be put first on PATH."""
    dossier.mkdir(parents=True, exist_ok=True)
    script = Path(__file__).resolve()
    (dossier / "docker").write_text(
        f'#!/bin/sh\nexec "{Path(python).as_posix()}" "{script.as_posix()}" "$@"\n', encoding="utf-8", newline="\n")
    (dossier / "docker.cmd").write_text(f'@"{python}" "{script}" %*\r\n', encoding="utf-8", newline="")
    return dossier


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
