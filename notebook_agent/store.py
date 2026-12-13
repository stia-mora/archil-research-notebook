"""Notebook storage.

The notebook is just files: ``notes/*.md``, ``index.md`` and ``journal.md``.
It lives on an Archil disk, mounted into whichever sandbox is currently
doing the work. Two filesystem backends implement the same tiny interface:

- :class:`LocalFS` -- a plain directory (tests, local development).
- :class:`SandboxFS` -- a directory inside an Archil sandbox, reached by
  running small Python snippets through the sandbox exec API. In the demo
  that directory is the mount point of the Archil disk, so every write
  lands on the disk, not on the sandbox's own root filesystem.
"""

from __future__ import annotations

import json
import re
import shlex
from datetime import datetime, timezone
from pathlib import Path


def slugify(text: str, max_len: int = 48) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (slug[:max_len].rstrip("-") or "note")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


class LocalFS:
    def __init__(self, root: str | Path):
        self.root = Path(root)

    def write_file(self, rel: str, content: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def append_file(self, rel: str, content: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(content)

    def read_file(self, rel: str) -> str | None:
        path = self.root / rel
        return path.read_text(encoding="utf-8") if path.exists() else None

    def list_files(self, rel: str) -> list[str]:
        path = self.root / rel
        if not path.exists():
            return []
        return sorted(p.name for p in path.iterdir() if p.is_file())


_SANDBOX_PY = r"""
import json, os, sys
payload = json.loads(sys.argv[1])
root, op, rel = payload["root"], payload["op"], payload["rel"]
path = os.path.join(root, rel)
if op == "write":
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8").write(payload["content"])
    print(json.dumps({"ok": True}))
elif op == "append":
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "a", encoding="utf-8").write(payload["content"])
    print(json.dumps({"ok": True}))
elif op == "read":
    content = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    print(json.dumps({"content": content}))
elif op == "list":
    names = sorted(os.listdir(path)) if os.path.isdir(path) else []
    print(json.dumps({"names": [n for n in names if os.path.isfile(os.path.join(path, n))]}))
"""


class SandboxFS:
    """Filesystem primitives inside a sandbox, via its exec API.

    ``exec_fn`` takes a shell command string and returns stdout text.
    """

    def __init__(self, exec_fn, root: str):
        self.exec_fn = exec_fn
        self.root = root.rstrip("/")

    def _run(self, op: str, rel: str, content: str | None = None):
        payload = {"root": self.root, "op": op, "rel": rel, "content": content}
        cmd = "python3 -c {} {}".format(
            shlex.quote(_SANDBOX_PY), shlex.quote(json.dumps(payload))
        )
        out = self.exec_fn(cmd)
        return json.loads(out.strip().splitlines()[-1])

    def write_file(self, rel: str, content: str) -> None:
        self._run("write", rel, content)

    def append_file(self, rel: str, content: str) -> None:
        self._run("append", rel, content)

    def read_file(self, rel: str) -> str | None:
        return self._run("read", rel)["content"]

    def list_files(self, rel: str) -> list[str]:
        return self._run("list", rel)["names"]


class Notebook:
    """Research notebook logic on top of any filesystem backend."""

    def __init__(self, fs):
        self.fs = fs

    def ensure_layout(self) -> None:
        if self.fs.read_file("index.md") is None:
            self.fs.write_file(
                "index.md",
                "# Research Notebook Index\n\n"
                "Notes written by the research agent. "
                "This file lives on an Archil disk.\n",
            )
        if self.fs.read_file("journal.md") is None:
            self.fs.write_file("journal.md", "# Agent Journal\n")

    def save_research_note(
        self, question: str, body_md: str, sources: list[dict], sandbox_name: str
    ) -> str:
        """Write a research note, update the index, append to the journal."""
        self.ensure_layout()
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        filename = f"{stamp}-{slugify(question)}.md"
        source_lines = "\n".join(
            f"{i}. [{s['title']}]({s['url']})" for i, s in enumerate(sources, 1)
        )
        content = (
            f"# {question}\n\n"
            f"_Researched {_now()} by sandbox `{sandbox_name}`._\n\n"
            f"{body_md.strip()}\n\n"
            f"## Sources\n\n{source_lines}\n"
        )
        self.fs.write_file(f"notes/{filename}", content)
        self.fs.append_file(
            "index.md", f"- [{question}](notes/{filename}) — {_now()}\n"
        )
        self.fs.append_file(
            "journal.md",
            f"\n## {_now()} — research (sandbox `{sandbox_name}`)\n\n"
            f"- Question: {question}\n"
            f"- Note: notes/{filename}\n"
            f"- Sources: {len(sources)}\n",
        )
        return filename

    def save_qa(self, question: str, answer: str, cited: list[str],
                sandbox_name: str) -> str:
        self.ensure_layout()
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        filename = f"{stamp}-qa-{slugify(question)}.md"
        cited_lines = "\n".join(f"- notes/{name}" for name in cited) or "- (none)"
        content = (
            f"# Q: {question}\n\n"
            f"_Answered {_now()} by sandbox `{sandbox_name}` "
            f"from earlier notes._\n\n{answer.strip()}\n\n"
            f"## Notes consulted\n\n{cited_lines}\n"
        )
        self.fs.write_file(f"notes/{filename}", content)
        self.fs.append_file(
            "index.md", f"- [Q: {question}](notes/{filename}) — {_now()}\n"
        )
        self.fs.append_file(
            "journal.md",
            f"\n## {_now()} — follow-up (sandbox `{sandbox_name}`)\n\n"
            f"- Question: {question}\n"
            f"- Cited notes: {', '.join(cited) or 'none'}\n"
            f"- Saved as: notes/{filename}\n",
        )
        return filename

    def list_notes(self) -> list[str]:
        return [n for n in self.fs.list_files("notes") if n.endswith(".md")]

    def read_index(self) -> str:
        return self.fs.read_file("index.md") or "(empty notebook)"

    def recall(self, query: str, limit: int = 3) -> list[tuple[str, str]]:
        """Keyword search over existing notes; returns (filename, content)."""
        terms = [t for t in re.findall(r"[a-z0-9]+", query.lower()) if len(t) > 2]
        scored = []
        for name in self.list_notes():
            content = self.fs.read_file(f"notes/{name}") or ""
            haystack = (name + " " + content).lower()
            score = sum(haystack.count(term) for term in terms)
            if score:
                scored.append((score, name, content))
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [(name, content) for _, name, content in scored[:limit]]
