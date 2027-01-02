"""Check the Git index before publishing. Never echo matched content."""

import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Only reviewed diagrams for the two READMEs are public. Keep all other media out.
DIAGRAMS = {
    "docs/figures/architecture.svg": "957a13506625f019bba34df35df7a76a4dc5366b9d3491563f26675cf5510491",
    "docs/figures/demo.svg": "9e2e50082376bdcfb1b0253c0f6fe3fe59abb7e6f29605eced44ff1beba26b4a",
    "docs/figures/scores.svg": "4bb470ce08aa8b4f5437d2cc22a1d265e98046274d3f39115bd8d0b1c995216b",
    "docs/figures/architecture.en.svg": "1a378f97ac68365a6787ef44e91b686c3e48003e5c2260523eb14fb17eb9a116",
    "docs/figures/demo.en.svg": "b2cf9327a54ed57e77e1a18cbc5ff87a6e4ee95f2278f144a8d5ae3a84124d16",
    "docs/figures/scores.en.svg": "21eb8cce17ca57f503bd930646bb2d465833df50cde723c49bb91c15e8ad099a",
}
ALLOW = re.compile(
    r"(?:\.gitignore|\.gitattributes|LICENSE|(?:README|CONTRIBUTING|CHANGELOG)(?:\.en)?\.md|"
    r"requirements\.txt|pyproject\.toml|"
    r"\.github/workflows/[\w-]+\.ya?ml|docs/[\w-]+\.md|"
    r"docs/(?:OPTIMIZATION|REPRODUCE|RETROSPECTIVE)\.en\.md|"
    r"(?:scripts|tableqa|tests)/[\w-]+\.py)"
)
BLOCK = {
    "credential": re.compile(
        r"\b(?:sk-[a-zA-Z0-9_-]{16,}|LTAI\w{12,}|gh[pousr]_\w{20,}|github_pat_\w{22,}|AKIA[0-9A-Z]{16})"
    ),
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "home path": re.compile(
        r"(?i)(?:[a-z]:[/\\]+Users[/\\]+|/(?:home|Users)/)[^/\\\s]+"
    ),
    "inline media": re.compile(r"base64,[a-zA-Z0-9+/]{40,}"),
    "config": re.compile(
        r"""(?i)(?:token|password|api[_-]?key)\s*[:=]\s*['"][^'"]{12,}['"]"""
    ),
}


def staged():
    if not (ROOT / ".git").exists():
        raise SystemExit("Run in a Git checkout after staging the source files.")

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)

    for record in git("ls-files", "--stage", "-z").split(b"\0"):
        if not record:
            continue
        meta, name = record.split(b"\t", 1)
        mode, digest, stage = meta.decode("ascii").split()
        yield (
            name.decode("utf8"),
            mode,
            stage,
            git("cat-file", "blob", digest) if mode.startswith("100") else b"",
        )


def audit(name, mode, stage, data):
    if stage != "0" or mode not in ("100644", "100755"):
        return ["unexpected path or mode"]
    if name in DIAGRAMS:
        if hashlib.sha256(data).hexdigest() != DIAGRAMS[name]:
            return ["unreviewed README diagram"]
    elif not ALLOW.fullmatch(name):
        return ["unexpected path or mode"]
    if len(data) > 256 * 1024 or b"\x00" in data:
        return ["large or binary"]
    try:
        text = data.decode("utf8")
    except UnicodeError:
        return ["not UTF-8"]
    return [label for label, pattern in BLOCK.items() if pattern.search(text)]


if __name__ == "__main__":
    errors = 0
    count = 0
    for item in staged():
        count += 1
        failures = audit(*item)
        if failures:
            errors += 1
            print(item[0], *failures, file=sys.stderr)
    print(f"Checked {count} staged/tracked files. Violations: {errors}")
    sys.exit(int(errors > 0 or count == 0))
