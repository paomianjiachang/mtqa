"""Check the Git index before publishing. Never echo matched content."""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOW = re.compile(
    r"(?:\.gitignore|\.gitattributes|README\.md|requirements\.txt|pyproject\.toml|"
    r"\.github/workflows/[\w-]+\.ya?ml|docs/[\w-]+\.md|(?:scripts|tableqa|tests)/[\w-]+\.py)"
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
    if stage != "0" or mode not in ("100644", "100755") or not ALLOW.fullmatch(name):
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
