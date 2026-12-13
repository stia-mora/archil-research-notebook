"""The research agent: gather sources, write notes, answer from memory."""

from __future__ import annotations

from . import sources as sources_mod
from .store import Notebook

RESEARCH_SYSTEM = (
    "You are a research agent writing a durable notebook entry. "
    "Use ONLY the numbered sources provided. Cite claims inline as [1], [2], "
    "matching the source numbers. Be concise and specific; do not invent "
    "facts, numbers, or sources."
)

ASK_SYSTEM = (
    "You are a research agent answering from your own earlier notebook "
    "entries, provided below with their filenames. Ground the answer in "
    "those notes and cite the note filename(s) you used, like "
    "(notes/<filename>). If the notes do not cover part of the question, "
    "say so plainly instead of guessing."
)


class ResearchAgent:
    def __init__(self, notebook: Notebook, llm, exec_fn=None, sandbox_name="local"):
        self.notebook = notebook
        self.llm = llm
        self.exec_fn = exec_fn  # sandbox exec, for fetching sources in-sandbox
        self.sandbox_name = sandbox_name

    def gather_sources(self, question: str) -> tuple[list[dict], str]:
        """Merge hits from several search phrasings; prefer substantive
        articles over stubs. Fetches from inside the sandbox when possible."""
        collected: dict[str, dict] = {}
        where = "host"
        for candidate in sources_mod.search_candidates(question):
            found = []
            if self.exec_fn is not None:
                try:
                    found = sources_mod.fetch_in_sandbox(self.exec_fn, candidate)
                    if found:
                        where = "sandbox"
                except Exception:
                    found = []
            if not found:
                found = sources_mod.fetch_on_host(candidate)
            for source in found:
                collected.setdefault(source["title"], source)
            substantive = [s for s in collected.values()
                           if len(s["extract"]) >= 500]
            if len(substantive) >= 3:
                break
        sources = sorted(collected.values(),
                         key=lambda s: -len(s["extract"]))[:4]
        return sources, where if sources else "none"

    def research(self, question: str, log=print) -> dict:
        found, where = self.gather_sources(question)
        if not found:
            raise RuntimeError(f"no sources found for: {question}")
        log(f"  fetched {len(found)} sources via {where}:")
        for i, s in enumerate(found, 1):
            log(f"    [{i}] {s['title']} — {s['url']}")
        source_block = "\n\n".join(
            f"[{i}] {s['title']}\n{s['extract']}" for i, s in enumerate(found, 1)
        )
        body = self.llm.chat(
            RESEARCH_SYSTEM,
            f"Research question: {question}\n\nSources:\n\n{source_block}\n\n"
            "Write the notebook entry in Markdown with exactly these sections:\n"
            "## Key findings\n(bullet points, each cited)\n"
            "## How it works\n(short explanation, cited)\n"
            "## Open questions\n(what the sources do not answer)",
        )
        filename = self.notebook.save_research_note(
            question, body, found, self.sandbox_name
        )
        log(f"  note written to disk: notes/{filename}")
        return {"filename": filename, "sources": found, "body": body}

    def ask(self, question: str, log=print) -> dict:
        recalled = self.notebook.recall(question)
        if not recalled:
            raise RuntimeError("no earlier notes match this question yet")
        log("  recalled earlier notes from the disk:")
        for name, _ in recalled:
            log(f"    - notes/{name}")
        notes_block = "\n\n---\n\n".join(
            f"### notes/{name}\n\n{content}" for name, content in recalled
        )
        answer = self.llm.chat(
            ASK_SYSTEM,
            f"Earlier notebook entries:\n\n{notes_block}\n\n"
            f"Follow-up question: {question}",
        )
        cited = [name for name, _ in recalled]
        filename = self.notebook.save_qa(
            question, answer, cited, self.sandbox_name
        )
        log(f"  answer saved to disk: notes/{filename}")
        return {"answer": answer, "cited": cited, "filename": filename}
