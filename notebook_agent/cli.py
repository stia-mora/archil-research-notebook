"""Command line interface.

    notebook research "How does gVisor isolate containers?"
    notebook ask "What trade-off did your notes mention?"
    notebook list
    notebook demo            # full cross-sandbox persistence demo

Each command spins up a fresh sandbox, mounts the notebook disk, does
its work, and pauses the sandbox. The notes stay on the disk.
"""

from __future__ import annotations

import argparse
import os
import time

from . import archil_backend
from .agent import ResearchAgent
from .llm import LLM
from .store import Notebook, SandboxFS

DISK_NAME = os.environ.get("NOTEBOOK_DISK", "research-notebook")
DEFAULT_TOPIC = (
    "How does gVisor isolate containers, and how does its approach "
    "differ from a hypervisor?"
)
DEFAULT_FOLLOWUP = (
    "Based on your earlier notes, what trade-off does gVisor make "
    "compared with running containers directly on the host kernel?"
)


def _stage(title: str) -> None:
    print(f"\n=== {title} ===", flush=True)


def _agent_in_sandbox(sandbox) -> ResearchAgent:
    exec_fn = archil_backend.exec_fn_for(sandbox)
    notebook = Notebook(SandboxFS(exec_fn, archil_backend.MOUNT_PATH))
    return ResearchAgent(notebook, LLM(), exec_fn=exec_fn, sandbox_name=sandbox.name)


def _fresh_sandbox(tag: str, disk):
    name = f"notebook-{tag}-{int(time.time())}"
    sandbox = archil_backend.create_sandbox(name, disk)
    print(f"  sandbox {sandbox.name} ({sandbox.id}) status={sandbox.status}, "
          f"disk mounted at {archil_backend.MOUNT_PATH}")
    return sandbox


def _pause(sandbox) -> None:
    paused = sandbox.pause()
    print(f"  sandbox {sandbox.name} paused (status={paused.status}); "
          "compute billing stops, notes stay on the disk")


def cmd_research(args) -> None:
    disk, created = archil_backend.ensure_disk(DISK_NAME)
    print(f"disk {disk.name} ({disk.id}) {'created' if created else 'reused'}")
    sandbox = _fresh_sandbox("research", disk)
    try:
        result = _agent_in_sandbox(sandbox).research(args.question)
        print(f"\n{result['body']}")
    finally:
        _pause(sandbox)


def cmd_ask(args) -> None:
    disk, _ = archil_backend.ensure_disk(DISK_NAME)
    sandbox = _fresh_sandbox("ask", disk)
    try:
        result = _agent_in_sandbox(sandbox).ask(args.question)
        print(f"\n{result['answer']}")
    finally:
        _pause(sandbox)


def cmd_list(args) -> None:
    disk, _ = archil_backend.ensure_disk(DISK_NAME)
    sandbox = _fresh_sandbox("list", disk)
    try:
        agent = _agent_in_sandbox(sandbox)
        print(agent.notebook.read_index())
        print("notes on disk:", agent.notebook.list_notes())
    finally:
        _pause(sandbox)


def cmd_demo(args) -> None:
    """The hackathon demo: research, kill the sandbox, recall from a new one."""
    _stage("1. The notebook disk (the agent's long-term workspace)")
    disk, created = archil_backend.ensure_disk(DISK_NAME)
    print(f"  disk {disk.name} ({disk.id}) region={disk.region} "
          f"{'created' if created else 'reused'}")

    _stage("2. Sandbox A researches a question and writes notes to the disk")
    sandbox_a = _fresh_sandbox("demo-a", disk)
    agent_a = _agent_in_sandbox(sandbox_a)
    print(f"  question: {args.topic}")
    try:
        result = agent_a.research(args.topic)
    except Exception:
        _pause(sandbox_a)
        raise
    print(f"\n{result['body']}\n")
    print("  files now on the disk (listed from inside sandbox A):")
    listing = archil_backend.exec_fn_for(sandbox_a)(
        f"find {archil_backend.MOUNT_PATH} -type f | sort"
    )
    for line in listing.strip().splitlines():
        print(f"    {line}")

    _stage("3. Sandbox A is paused -- the agent's 'hands' are gone")
    _pause(sandbox_a)

    _stage("4. A brand-new sandbox B mounts the same disk and recalls the notes")
    try:
        sandbox_b = _fresh_sandbox("demo-b", disk)
    except Exception:
        # If a paused sandbox still holds the mount, stop A and retry once.
        print("  mount busy; stopping sandbox A and retrying")
        sandbox_a.stop()
        sandbox_b = _fresh_sandbox("demo-b", disk)
    try:
        agent_b = _agent_in_sandbox(sandbox_b)
        print(f"  follow-up: {args.followup}")
        answer = agent_b.ask(args.followup)
        print(f"\n{answer['answer']}\n")
        print("  notebook index as seen by sandbox B:")
        print(agent_b.notebook.read_index())
    finally:
        _pause(sandbox_b)

    _stage("Demo complete")
    print("  Two different sandboxes, one disk: the second sandbox answered")
    print("  from notes the first one wrote. Sandboxes are disposable;")
    print("  the notebook on the Archil disk is the agent's memory.")


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="notebook", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("research", help="research a question, save a note")
    p.add_argument("question")
    p.set_defaults(func=cmd_research)

    p = sub.add_parser("ask", help="answer a follow-up from earlier notes")
    p.add_argument("question")
    p.set_defaults(func=cmd_ask)

    sub.add_parser("list", help="show the notebook index").set_defaults(func=cmd_list)

    p = sub.add_parser("demo", help="full cross-sandbox persistence demo")
    p.add_argument("--topic", default=DEFAULT_TOPIC)
    p.add_argument("--followup", default=DEFAULT_FOLLOWUP)
    p.set_defaults(func=cmd_demo)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
