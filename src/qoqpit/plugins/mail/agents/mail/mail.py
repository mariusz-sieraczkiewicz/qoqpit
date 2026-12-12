"""Search and read the person's mailboxes through Himalaya, and change nothing.

The mailboxes, and how they sign in, are Himalaya's own configuration; this command keeps
no address and no password. It only lists mailboxes and folders, searches and reads, and
reads with --preview, so that a mail the person has not seen stays unseen.
"""

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Any

TIMEOUT = 120
"""Seconds one request to a mailbox may take."""
ATTEMPTS = 2
"""A mail server sometimes drops a request; it is made once more before it counts as failed."""
AT_ONCE = 4
FILTERS = ("from", "to", "subject", "body")
REFUSED, USAGE = 1, 2
COLOUR = re.compile(r"\x1b\[[0-9;]*m")


class MailError(Exception):
    def __init__(self, message: str, code: int = REFUSED) -> None:
        super().__init__(message)
        self.code = code


def himalaya(*arguments: str) -> str:
    program = shutil.which("himalaya")
    if program is None:
        raise MailError("Himalaya is not installed on this computer", USAGE)
    reason = ""
    for _ in range(ATTEMPTS):
        try:
            done = subprocess.run(  # noqa: S603 - a fixed program, no shell
                [program, *arguments],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=TIMEOUT,
                check=False,
            )
        except subprocess.TimeoutExpired:
            reason = f"no answer within {TIMEOUT} s"
            continue
        # A query it cannot read ends in success, with the error and no answer.
        if done.returncode == 0 and (done.stdout.strip() or "Error:" not in done.stderr):
            return done.stdout
        said = [line.strip() for line in COLOUR.sub("", done.stderr).splitlines() if line.strip()]
        reason = next((line for line in said if line != "Error:"), "Himalaya failed")
    raise MailError(re.sub(r"^(Error:\s*)?(\d+:\s*)?", "", reason))


def listed(*arguments: str) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = json.loads(himalaya("--output=json", *arguments))
    return found


def mailboxes() -> list[str]:
    return [box["name"] for box in listed("account", "list")]


def folders(mailbox: str) -> list[str]:
    found = listed("folder", "list", f"--account={mailbox}")
    return [folder["name"] for folder in found if folder["name"]]


def pattern(value: str) -> str:
    """A value as Himalaya's query takes one word: its spaces and brackets escaped. A quote
    at its start would open a quoted word, which cannot be escaped, so it is left out."""
    return re.sub(r"([\\ ()])", r"\\\1", " ".join(value.split()).lstrip("\"'"))


def query(arguments: argparse.Namespace) -> list[str]:
    given = [(name, value) for name in FILTERS if (value := getattr(arguments, name)) is not None]
    words = [[name, pattern(value)] for name, value in given]
    if empty := next((name for name, value in words if not value), None):
        raise MailError(f"--{empty} holds no words", USAGE)
    dates = [[name, str(day)] for name in ("after", "before") if (day := getattr(arguments, name))]
    if arguments.any and dates:
        raise MailError("--any joins the texts to find; leave the dates out", USAGE)
    joined: list[str] = []
    for part in [*words, *dates]:
        if joined:
            joined.append("or" if arguments.any else "and")
        joined += part
    return joined


def when(mail: dict[str, Any]) -> dt.datetime:
    try:
        found = dt.datetime.fromisoformat(mail["date"])
    except ValueError:
        return dt.datetime.min.replace(tzinfo=dt.UTC)
    return found if found.tzinfo else found.replace(tzinfo=dt.UTC)


def person(who: dict[str, Any] | None) -> str:
    if not who:
        return ""
    name, address = who.get("name"), who.get("addr") or ""
    return f"{name} <{address}>" if name else address


def one_search(mailbox: str, folder: str, words: list[str], limit: int) -> list[dict[str, Any]]:
    found = listed(
        "envelope",
        "list",
        f"--account={mailbox}",
        f"--folder={folder}",
        f"--page-size={limit}",
        *(["--", *words] if words else []),
    )
    return [
        {
            "mailbox": mailbox,
            "folder": folder,
            "id": mail["id"],
            "date": mail["date"],
            "from": person(mail.get("from")),
            "to": person(mail.get("to")),
            "subject": mail.get("subject", ""),
            "attachment": mail.get("has_attachment", False),
            "seen": "Seen" in mail.get("flags", []),
        }
        for mail in found
    ]


def search(arguments: argparse.Namespace) -> dict[str, Any]:
    """Search each folder of each mailbox, at once; a mailbox that fails does not hide
    what the others hold."""
    words = query(arguments)
    failed: list[dict[str, str]] = []
    places: list[tuple[str, str]] = []
    for mailbox in arguments.mailbox or mailboxes():
        try:
            names = folders(mailbox) if arguments.all_folders else arguments.folder or ["INBOX"]
        except MailError as error:
            failed.append({"mailbox": mailbox, "folder": "", "reason": str(error)})
            continue
        places += [(mailbox, folder) for folder in names]
    found: list[dict[str, Any]] = []
    more: list[dict[str, str]] = []
    with ThreadPoolExecutor(max_workers=AT_ONCE) as threads:
        asked = [
            (mailbox, folder, threads.submit(one_search, mailbox, folder, words, arguments.limit))
            for mailbox, folder in places
        ]
        for mailbox, folder, answer in asked:
            try:
                mails = answer.result()
            except MailError as error:
                failed.append({"mailbox": mailbox, "folder": folder, "reason": str(error)})
                continue
            found += mails
            if len(mails) >= arguments.limit:
                more.append({"mailbox": mailbox, "folder": folder})
    found.sort(key=when, reverse=True)
    return {"mails": found, "failed": failed, "mayHoldMore": more}


def read(mailbox: str, id: str, folder: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", id):
        raise MailError(f"not a mail id: {id!r}", USAGE)
    return himalaya(
        "message", "read", "--preview", f"--account={mailbox}", f"--folder={folder}", "--", id
    )


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="mail.py", description=__doc__.split("\n\n")[0])
    commands = top.add_subparsers(dest="command", required=True)
    commands.add_parser("mailboxes", help="the mailboxes there are")
    of = commands.add_parser("folders", help="the folders of a mailbox")
    of.add_argument("mailbox")
    find = commands.add_parser("search", help="search mail, the newest first")
    find.add_argument("--mailbox", action="append", help="one mailbox; all without it")
    find.add_argument("--folder", action="append", help="a folder; INBOX without it")
    find.add_argument("--all-folders", action="store_true", help="every folder of each mailbox")
    for name in FILTERS:
        find.add_argument(f"--{name}", help=f"text the {name} holds")
    find.add_argument("--any", action="store_true", help="match any of the texts, not all")
    for name in ("after", "before"):
        find.add_argument(f"--{name}", type=dt.date.fromisoformat, help="yyyy-mm-dd, not included")
    find.add_argument("--limit", type=int, default=20, help="mails of each folder (default 20)")
    one = commands.add_parser("read", help="one mail, left unseen if it was")
    one.add_argument("mailbox")
    one.add_argument("id")
    one.add_argument("--folder", default="INBOX")
    return top


def run(arguments: argparse.Namespace) -> str:
    match arguments.command:
        case "mailboxes":
            return json.dumps(mailboxes(), ensure_ascii=False)
        case "folders":
            return json.dumps(folders(arguments.mailbox), ensure_ascii=False)
        case "search":
            return json.dumps(search(arguments), ensure_ascii=False, indent=1)
        case _:
            return read(arguments.mailbox, arguments.id, arguments.folder)


def main() -> int:
    arguments = parser().parse_args()
    try:
        said = run(arguments)
    except MailError as error:
        sys.stderr.write(f"mail.py: {error}\n")
        return error.code
    sys.stdout.write(said.rstrip("\n") + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
