# archil-research-notebook

**A research agent whose memory lives on an Archil disk. Sandboxes are
disposable hands; the notebook is forever.**

Most agents keep their working state inside the machine they happen to be
running on. Kill the machine, lose the research. This agent inverts that:
its entire workspace — notes, sources, index, journal — is plain Markdown
files on an [Archil](https://archil.com) disk. Each task runs in a fresh
Archil sandbox that mounts the disk, does its work, and gets paused or
thrown away. The next sandbox mounts the same disk and picks up exactly
where the last one left off, citing its own earlier notes.

Built for the Archil Holiday Hackathon (Dec 2026).

## How it uses Archil

| Archil piece | Role in this project |
|---|---|
| **Disk** (`research-notebook`) | The agent's long-term workspace: `notes/*.md`, `index.md`, `journal.md`. Survives every sandbox. |
| **Sandbox** (1 vCPU / 2 GiB, per task) | Disposable compute. Created fresh for each command with the disk mounted at `/mnt/notebook`, paused when done so compute billing stops. |
| **Sandbox exec API** | The agent fetches sources from inside the sandbox and reads/writes note files on the mounted disk through exec. |

```
                 ┌────────────────────────────────────┐
                 │  Archil disk: research-notebook    │
                 │    notes/20261213-...-gvisor.md     │
                 │    index.md   journal.md           │
                 └───────▲──────────────────▲─────────┘
                  mount  │                  │  mount
              ┌──────────┴───────┐  ┌───────┴──────────┐
              │  Sandbox A       │  │  Sandbox B       │
              │  research ──────▶│  │  ask: recall ───▶│
              │  (then paused)   │  │  (brand new)     │
              └──────────────────┘  └──────────────────┘
```

## What it does

- `notebook research "<question>"` — a fresh sandbox fetches real sources
  (Wikipedia), an LLM distills them into a cited Markdown note, and the
  note + index + journal are written to the disk.
- `notebook ask "<follow-up>"` — a *different* fresh sandbox mounts the
  same disk, keyword-recalls earlier notes, and answers from them, citing
  the note files it used. The Q&A is saved back to the notebook.
- `notebook list` — shows the notebook index as stored on the disk.
- `notebook demo` — the full story in one run: sandbox A researches,
  gets paused, sandbox B (brand new) answers a follow-up from A's notes.

Notes are never fabricated: the source list in every note is generated
from the actual pages fetched, and the LLM is instructed to cite only
those sources.

## Run it

```bash
pip install archil
pip install -e .

export ARCHIL_API_KEY="key-..."          # Archil console → API Keys
export ARCHIL_REGION="aws-us-west-2"     # region with sandboxes + disks
export LLM_API_KEY="..."                 # any OpenAI-compatible endpoint
export LLM_BASE_URL="https://ai-gateway.vercel.sh/v1"   # example
export LLM_MODEL="google/gemini-2.5-flash"              # example

notebook demo
```

Or step by step:

```bash
notebook research "How does gVisor isolate containers, and how does its approach differ from a hypervisor?"
notebook ask "Based on your earlier notes, what trade-off does gVisor make?"
notebook list
```

Optional: `NOTEBOOK_DISK` overrides the disk name (default
`research-notebook`). The disk is created on first use and reused after
that. Sandboxes are paused after each command; delete them in the Archil
console whenever you like — the notebook is on the disk, not in them.

## Demo

`notebook demo` prints each stage: disk creation/reuse, sandbox A
researching (sources fetched from inside the sandbox), the files on the
disk, sandbox A pausing, then sandbox B mounting the same disk and
answering a follow-up from A's notes with citations.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

Tests run the notebook logic against a local directory (the same code
path the sandbox backend uses) with a fake LLM — no Archil or LLM calls.

## Layout

- `notebook_agent/store.py` — notebook files + local/sandbox filesystems
- `notebook_agent/sources.py` — Wikipedia source fetching (in-sandbox or host)
- `notebook_agent/llm.py` — minimal OpenAI-compatible chat client
- `notebook_agent/archil_backend.py` — disk + sandbox lifecycle via the Archil SDK
- `notebook_agent/agent.py` — research / recall-and-answer logic
- `notebook_agent/cli.py` — `research` / `ask` / `list` / `demo` commands

## License

MIT

Sample output from a real demo run (the exact files the agent wrote to the disk) is in [`examples/agent-notebook/`](examples/agent-notebook/).
