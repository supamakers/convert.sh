"""Exercise onboarding, destination conflicts and rollback outside the real home.

Pass a generated installer to additionally test the neighboring distribution ZIP.
"""

import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(folder, script, *args, ok=True, env=None):
    variables = {**os.environ, "HOME": str(folder)}
    for name in ("CODEX_HOME", "PREFIX", "CLAUDE_CONFIG_DIR", "CONVERT_SH_ARCHIVE_DIR"):
        variables.pop(name, None)
    result = subprocess.run(
        ["sh", script, *args], env={**variables, **(env or {})}, capture_output=True,
        cwd=folder, timeout=45,
    )
    assert (result.returncode == 0) == ok, (args, result.stdout, result.stderr)
    return result


def verify(folder, root, binary):
    assert (root / "SKILL.md").read_bytes() == (ROOT / "skills/convert-sh/SKILL.md").read_bytes()
    assert (root / "references/formats.md").is_file()
    link = root / "bin/convert.sh"
    assert link.is_symlink() and link.resolve() == binary.resolve()

    def call(*args):
        return json.loads(subprocess.check_output(
            [link, *args], cwd=folder, env={**os.environ, "PATH": "/nonexistent"}, timeout=30
        ))

    assert call("doctor")["core_pairs"] == 30
    assert call("formats", "--core", "--from", "csv")["pairs"] == 2
    (folder / "input.csv").write_text("code,city\n007,London\n")
    assert call("plan", "input.csv", "--to", "json")["tier"] == "core"
    target = folder / "input.json"
    assert not target.exists()
    assert call("input.csv", "--to", "json")["bytes"] == target.stat().st_size
    assert json.loads(target.read_text()) == [{"code": "007", "city": "London"}]
    target.unlink()


def check(folder, script):
    other = folder / "another agent" / "skills"
    codex = folder / ".agents/skills/convert-sh"
    claude = folder / ".claude/skills/convert-sh"
    binary = folder / ".local/bin/convert.sh"
    args = ("--codex", "--claude", "--skill-dir", str(other))
    run(folder, script, "--skill-dir", "relative", ok=False)
    assert not binary.exists()
    claude.parent.mkdir(parents=True)
    claude.symlink_to(folder / "absent")
    run(folder, script, *args, ok=False)
    assert claude.is_symlink() and not binary.exists() and not codex.exists()
    claude.unlink()

    # A later skill fails after the first was created. No partial install remains.
    blocker = folder / "blocker"
    blocker.write_text("keep")
    run(folder, script, "--codex", "--skill-dir", str(blocker / "nested"), ok=False)
    assert blocker.read_text() == "keep"
    assert not binary.exists() and not codex.exists()
    assert not list(binary.parent.glob(".convert-sh.*"))

    run(folder, script, *args)
    for skill in (codex, claude, other / "convert-sh"):
        verify(folder, skill, binary)
    saved = binary.read_bytes()
    run(folder, script, *args, ok=False)
    assert binary.read_bytes() == saved
    print("Codex, Claude Code and custom skill installs, offline conversions, conflicts and rollback OK")


def release(folder, installer):
    copied = folder / installer.name
    shutil.copyfile(installer, copied)
    host = platform.system().lower()
    cpu = {"aarch64": "arm64"}.get(platform.machine(), platform.machine())
    version = subprocess.check_output([ROOT / "dist/convert.sh", "--version"], text=True).split()[1]
    name = f"convert-sh-{version}-{host}-{cpu}.zip"
    package = folder / name
    package.write_bytes(b"bad archive")
    failed = run(folder, copied, "--claude", ok=False)
    assert b"SHA-256 mismatch" in failed.stderr and not (folder / ".local").exists()
    shutil.copyfile(installer.parent / name, package)
    run(folder, copied, "--claude")
    verify(folder, folder / ".claude/skills/convert-sh", folder / ".local/bin/convert.sh")
    print("Standalone installer rejected tampering and installed the verified release")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="agent pilot ") as home:
        check(Path(home), ROOT / "install.sh")
    if len(sys.argv) == 2:
        with tempfile.TemporaryDirectory(prefix="offline release ") as home:
            release(Path(home), Path(sys.argv[1]).resolve())
