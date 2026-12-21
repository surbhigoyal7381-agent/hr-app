#!/usr/bin/env python3
"""Fail if a login password is written into the seed and demo scripts.

Why this exists
---------------
The repository history scan of 2026-09-17 found three shared demo passwords
sitting in public code, for sites anyone on the internet can reach. Slice 015
took them out: every script that creates users now reads its password from an
environment variable and stops if it is not set.

That fix only stays fixed if something checks. This is that something. It is a
plain text check - no bench, no database - run by the CI lint job, in the same
shape as scripts/check_api_paths.py and scripts/check_nginx_conf.py.

It lives here rather than in a Frappe test because CI copies only hrms/,
alvoraa_goals/ and alvoraa_portal/ into the bench. demo/ never gets there, so a
unittest could not see the files it is meant to guard and would skip for ever.

**This file scans itself.** The first version carried the two real leaked values
in a comment, which is exactly the thing it exists to stop. Nothing in here may
contain a password-shaped assignment, and no example may be a real value.

Widened on 2026-12-21 (ALV-761)
-------------------------------
The local developer stack carried a MariaDB root password in three of its
files for months. Two separate reasons, both fixed here:

1. The check looked only at demo/ and docs/pp_jewellers/. It now also reads
   hrms/docker/ and deploy/.
2. Two shapes walked straight past the rules. ``${VAR:-literal}`` starts with
   a "$", and the "a value starting with $ is a reference" rule waved it
   through without looking past the ``:-``. And ``KEY: literal`` with no
   quotes fell between two rules - one wants a quoted value, the other wants
   an "=". Both are now caught, and ``--self-test`` keeps them caught.

``${VAR:?message}`` is the shape to use instead of ``${VAR:-default}``: it
stops with a clear message rather than inventing a weak password.

What counts as a failure
------------------------
1. A password-shaped name given a literal value, in any of the shapes that
   have actually appeared in this repository: a module constant such as
   DEMO_PASSWORD; a plain local called password; a dict key such as
   new_password handed to frappe.get_doc; and an unquoted shell assignment
   of a variable whose name ends in PASSWORD. No example of one is written
   out here, because this file scans itself.
2. A password written between backticks in a document.

A value is fine when it is empty (the fail-closed default), a placeholder in
angle brackets, or a reference to something else - an environment variable, a
shell variable, a template expansion.

Test files are not scanned: made-up values are their input, not a credential.

Run it by hand from the repository root:

    python scripts/check_no_demo_passwords.py
"""

from __future__ import annotations

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Folders where a leaked password would end up on a real tenant.
SCAN_DIRS = [
    "demo",
    "docs/pp_jewellers",
    # ALV-761: the local developer stack had a MariaDB root password written
    # into three of its files for months. This check never looked here.
    "hrms/docker",
    # The scripts and compose files that stand up dev and production. The
    # passwords themselves live in deploy/envs/*.env, which git ignores; this
    # catches one being written into a tracked file beside them.
    "deploy",
]

# Files outside those folders that create users, plus this script itself.
SCAN_FILES = [
    "alvoraa_portal/alvoraa_portal/demo_setup.py",
    "alvoraa_portal/alvoraa_portal/demo_seeder.py",
    # Slice 182 (AC-36): the module that makes the starting password.
    "alvoraa_portal/alvoraa_portal/joiner_login.py",
    "scripts/check_no_demo_passwords.py",
]

SCAN_SUFFIXES = (".py", ".sh", ".md", ".js", ".json", ".yml", ".yaml", ".txt")

SKIP_DIR_NAMES = {"__pycache__", "node_modules", "tests", "test"}

WORDS = r"password|passwd|pwd|secret|admin_pass"

# A password-shaped key given a quoted value: a module constant, a plain local,
# or a dict key such as the one frappe.get_doc takes for a new user's password.
# The optional quote after the key is what catches the dict-key form, which the
# first version of this check missed - and that was the exact line that had to
# be removed from demo_setup.py.
QUOTED_ASSIGN = re.compile(
    rf"""(?ix)
    (?<![A-Za-z0-9_\-])
    (?P<key>[A-Za-z0-9_\-]* (?:{WORDS}) [A-Za-z0-9_\-]*)
    ["']? \s* (?: = | : ) =? \s*
    (?P<q>["'])(?P<val>.*?)(?P=q)
    """
)

# An unquoted shell assignment - the shape that would appear in run_all.sh or
# in a docker exec line. A quoted value is left to QUOTED_ASSIGN above, so the
# value here may not start with a quote.
SHELL_ASSIGN = re.compile(
    rf"""(?ix)
    (?<![A-Za-z0-9_\-])
    (?P<key>[A-Za-z0-9_]* (?:{WORDS}) [A-Za-z0-9_]*)
    = (?P<val>[^\s"'`#;)\]]+)
    """
)

# A shell or compose default written into the parameter expansion itself:
# ${VAR:-literal} or ${VAR:=literal}. The whole value starts with "$", so the
# "^\$" rule in SAFE_VALUE below waved it straight through - which is exactly
# how ALV-761 sat in hrms/docker for months, in a public repository.
#
# These stay safe, and must: ${VAR} and $VAR are plain references;
# ${VAR:?message} refuses rather than defaulting, which is the shape we want
# people to use; ${VAR:-} and ${VAR:-$OTHER} carry no literal of their own.
SHELL_DEFAULT = re.compile(r"\$\{ [A-Za-z_][A-Za-z0-9_]* : [-=] (?P<val>[^}]*) \}", re.VERBOSE)

# An unquoted value after a YAML key - "KEY: value" with no quotes. It falls
# between the two rules above: QUOTED_ASSIGN accepts a ":" separator but needs
# a quoted value, and SHELL_ASSIGN needs an "=". That gap is how ALV-761's
# docker-compose.yml line passed. Only applied to .yml and .yaml files, so a
# sentence in a document that happens to read "Password: ..." is left to
# MARKDOWN_PW below.
YAML_ASSIGN = re.compile(
    rf"""(?ix)
    ^ \s* -? \s*
    (?P<key>[A-Za-z0-9_\-]* (?:{WORDS}) [A-Za-z0-9_\-]*)
    \s* : [ \t]+
    (?P<val>[^\s\#"\'][^\#\n]*?) \s* $
    """
)

# A password quoted in a sentence in a document.
MARKDOWN_PW = re.compile(r"(?i)password[^\n`]{0,40}`(?P<val>[^`\n]{4,64})`")

# Values that are not a password: empty, a placeholder, or a reference to
# something else. There is deliberately NO "contains the word password" escape
# here - the first version had one, and it waved through a literal that merely
# contained that word.
SAFE_VALUE = re.compile(
    r"""(?x)
    ^\s*$                                  # empty -> the fail-closed default
    | ^<.*>$                               # <a new, strong password>
    | ^\$                                  # $VAR, ${VAR}
    | ^\{\{ | ^%\( | ^\{[A-Za-z_]          # {{ secrets.X }}, %(name)s, {value}
    | ^(?:x{3,}|\*{3,}|\.{3,}|-{3,})$      # xxxx, ****, ----
    | ^(?:none|null|true|false|0|1)$
    | ^(?:os\.environ|environ|getenv)      # a value read from the environment
    """,
    re.IGNORECASE,
)


def _is_test_path(rel: str) -> bool:
    """True for a test file. Matched on path PARTS, not as a substring.

    The first version matched "test_" anywhere in the path, so a folder like
    demo/latest_helpers/ was skipped by accident.
    """
    parts = rel.split("/")
    if any(part in ("tests", "test") for part in parts[:-1]):
        return True
    name = parts[-1]
    return name.startswith("test_") or name.endswith(("_test.py", "_tests.py"))


def _files() -> list[str]:
    out: list[str] = []
    for rel in SCAN_DIRS:
        base = os.path.join(ROOT, rel)
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIR_NAMES]
            for name in filenames:
                if name.endswith(SCAN_SUFFIXES):
                    out.append(os.path.join(dirpath, name))
    for rel in SCAN_FILES:
        path = os.path.join(ROOT, rel)
        if os.path.exists(path):
            out.append(path)

    keep = []
    for path in out:
        rel = os.path.relpath(path, ROOT).replace("\\", "/")
        if not _is_test_path(rel):
            keep.append(path)
    return keep


def _mask(value: str) -> str:
    """Never print the thing we are complaining about."""
    return (value[:2] + "...") if len(value) > 2 else "..."


def _unsafe_reason(value: str) -> str | None:
    """None when a value is fine. Otherwise the sentence to show the developer.

    Two different mistakes need two different sentences. A plain literal needs
    "read it from the environment". A reference that carries its own default -
    ${VAR:-secret} - is already read from the environment, so that advice
    would read as nonsense; what it needs is the one character that turns a
    default into a refusal.
    """
    for match in SHELL_DEFAULT.finditer(value):
        default = match.group("val")
        if not SAFE_VALUE.search(default):
            return (
                f"falls back to a built-in default ({_mask(default)}) when the "
                f"environment does not set it - use ${{VAR:?message}} instead of "
                f"${{VAR:-default}}, so it stops with a clear message"
            )
    if SAFE_VALUE.search(value):
        return None
    return (
        f"is set to a literal value ({_mask(value)}) - read it from an "
        f"environment variable and stop if it is not set"
    )


def scan_line(rel: str, line: str) -> list[str]:
    """Every complaint about one line. Separate so a harness can drive it."""
    found = []
    for match in QUOTED_ASSIGN.finditer(line):
        reason = _unsafe_reason(match.group("val"))
        if reason:
            found.append(f"{match.group('key')} {reason}")
    for match in SHELL_ASSIGN.finditer(line):
        reason = _unsafe_reason(match.group("val"))
        if reason:
            found.append(f"{match.group('key')} {reason}")
    if rel.endswith((".yml", ".yaml")):
        for match in YAML_ASSIGN.finditer(line):
            reason = _unsafe_reason(match.group("val"))
            if reason:
                found.append(f"{match.group('key')} {reason}")
    if rel.endswith(".md"):
        for match in MARKDOWN_PW.finditer(line):
            value = match.group("val")
            if SAFE_VALUE.search(value) or value.isupper() or " " in value:
                continue
            found.append(
                f"a password ({_mask(value)}) is written in the document - "
                f"name the environment variable instead"
            )
    return found


# Every rule, with a line it must catch and a line it must leave alone. A rule
# nothing exercises is a rule that quietly stops working: the "^\$" escape in
# SAFE_VALUE was correct when written and became the ALV-761 hole later, and
# nothing noticed for months. Run with --self-test; CI runs it before the scan.
#
# The must-FAIL fixtures are ASSEMBLED from pieces rather than written out,
# because this file scans itself (see the module docstring). The first version
# of this self-test wrote them literally and the scan reported all eight - the
# check catching its own test data. The must-PASS fixtures are safe by
# definition, so those stay readable; if an edit ever makes one of them unsafe,
# the self-run scan reports it. The two halves cover each other.
_W = "PASS" + "WORD"
_DB = "DB_ROOT_" + _W
_ADMIN = "ADMIN_" + _W
_MYSQL = "MYSQL_ROOT_" + _W
_ANY = "DB_" + _W
_V = "NotARealValueXyz"

SELF_TEST_MUST_FAIL = [
    ("x.sh", f'{_DB}="${{{_DB}:-{_V}}}"', "a :- default"),
    ("x.sh", f'{_ADMIN}="${{{_ADMIN}:-{_V}}}"', "a :- default on the admin one"),
    ("x.sh", f'{_ANY}="${{{_ANY}:={_V}}}"', "a := default"),
    ("x.sh", f"{_DB}={_V}", "an unquoted shell literal"),
    ("x.sh", f'{_DB}="{_V}"', "a quoted shell literal"),
    ("x.yml", f"      {_MYSQL}: {_V}", "an unquoted YAML literal"),
    ("x.yml", f"      - {_ANY}={_V}", "a YAML list-item literal"),
    ("x.yaml", f"      {_ANY.lower()}: {_V}", "a lowercase YAML key"),
    ("x.py", f'{_W.lower()} = "{_V}"', "a python literal"),
    ("x.py", f'"new_{_W.lower()}": "{_V}"', "a dict key"),
]

SELF_TEST_MUST_PASS = [
    ("x.sh", 'DB_ROOT_PASSWORD="${DB_ROOT_PASSWORD:?ERROR: must be set.}"', "the :? refusal"),
    ("x.sh", 'DB_ROOT_PASSWORD="${DB_ROOT_PASSWORD}"', "a braced reference"),
    ("x.sh", 'DB_ROOT_PASSWORD="$DB_ROOT_PASSWORD"', "a bare reference"),
    ("x.sh", 'DB_ROOT_PASSWORD="${DB_ROOT_PASSWORD:-}"', "an empty default: fail-closed"),
    ("x.sh", 'DB_ROOT_PASSWORD="${DB_ROOT_PASSWORD:-$OTHER}"', "a default that is itself a reference"),
    ("x.yml", "      MYSQL_ROOT_PASSWORD: ${LOCAL_DB_ROOT_PASSWORD:?set it in .env}", "compose, the :? refusal"),
    ("x.yml", "      - DB_ROOT_PASSWORD=${LOCAL_DB_ROOT_PASSWORD:?set it in .env}", "compose list item, the same"),
    ("x.yml", '      MYSQL_ROOT_PASSWORD: ""', "a quoted empty value"),
    ("x.yml", "      MYSQL_ROOT_PASSWORD: '<a strong value>'", "a quoted placeholder"),
    ("x.yml", "      # MYSQL_ROOT_PASSWORD: see the secret store", "a comment"),
    ("x.md", "| `DB_ROOT_PASSWORD` | cloud secret store | note |", "a document table row"),
    ("x.py", 'password = os.environ["DB_ROOT_PASSWORD"]', "read from the environment"),
]


def self_test() -> int:
    """Prove every rule can fail, and that none of them cries wolf."""
    wrong = []
    for rel, line, why in SELF_TEST_MUST_FAIL:
        if not scan_line(rel, line):
            wrong.append(f"  NOT CAUGHT, and it must be: {why} ({rel})")
    for rel, line, why in SELF_TEST_MUST_PASS:
        notes = scan_line(rel, line)
        if notes:
            wrong.append(f"  WRONGLY CAUGHT, it is fine: {why} ({rel}) -> {notes[0]}")
    total = len(SELF_TEST_MUST_FAIL) + len(SELF_TEST_MUST_PASS)
    if wrong:
        print(f"check_no_demo_passwords self-test FAILED, {len(wrong)} of {total} wrong:")
        print("\n".join(wrong))
        return 1
    print(f"check_no_demo_passwords self-test passed "
          f"({len(SELF_TEST_MUST_FAIL)} must-fail, {len(SELF_TEST_MUST_PASS)} must-pass).")
    return 0


def main() -> int:
    if "--self-test" in sys.argv[1:]:
        return self_test()

    findings: list[str] = []

    for path in _files():
        rel = os.path.relpath(path, ROOT).replace("\\", "/")
        try:
            with open(path, encoding="utf-8") as handle:
                lines = handle.read().splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        for number, line in enumerate(lines, 1):
            findings.extend(f"{rel}:{number}: {note}" for note in scan_line(rel, line))

    if findings:
        print("Demo or seed passwords must not be written into the repository.")
        print("The 2026-09-17 history scan found three of them live on public sites.")
        print("")
        for line in findings:
            print(f"  {line}")
        print("")
        print("Fix: read the value from an environment variable and stop with a")
        print("clear message when it is not set. Never add a built-in default.")
        return 1

    print(f"No demo or seed password literals found ({len(_files())} files scanned).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
