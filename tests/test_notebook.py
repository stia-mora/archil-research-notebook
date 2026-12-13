import tempfile
import unittest
from pathlib import Path

from notebook_agent.agent import ResearchAgent
from notebook_agent.sources import parse_wikipedia
from notebook_agent.store import LocalFS, Notebook, slugify


class FakeLLM:
    def chat(self, system, user, max_tokens=2000):
        if "notebook entry" in system:
            return "## Key findings\n- MicroVMs use a hypervisor [1]."
        return "A microVM differs from a container (notes cited)."


class NotebookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.notebook = Notebook(LocalFS(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_slugify(self):
        self.assertEqual(slugify("How do microVMs work?"), "how-do-microvms-work")
        self.assertEqual(slugify("???"), "note")

    def test_save_research_updates_index_and_journal(self):
        name = self.notebook.save_research_note(
            "How do microVMs work?",
            "## Key findings\n- Fast boot [1].",
            [{"title": "Firecracker", "url": "https://en.wikipedia.org/wiki/Firecracker"}],
            sandbox_name="demo-a",
        )
        self.assertIn(name, self.notebook.list_notes())
        note = Path(self.tmp.name, "notes", name).read_text()
        self.assertIn("https://en.wikipedia.org/wiki/Firecracker", note)
        self.assertIn("demo-a", note)
        self.assertIn(name, self.notebook.read_index())
        journal = Path(self.tmp.name, "journal.md").read_text()
        self.assertIn("How do microVMs work?", journal)

    def test_recall_finds_relevant_note(self):
        self.notebook.save_research_note(
            "MicroVM isolation", "hypervisor isolation boundary", [], "a"
        )
        self.notebook.save_research_note(
            "Sourdough starters", "flour and water", [], "a"
        )
        recalled = self.notebook.recall("microVM hypervisor isolation")
        self.assertEqual(len(recalled), 1)
        self.assertIn("microvm", recalled[0][0])

    def test_agent_research_and_ask_roundtrip(self):
        agent = ResearchAgent(self.notebook, FakeLLM(), sandbox_name="demo-a")
        agent.gather_sources = lambda q: (
            [{"title": "Firecracker", "url": "https://example.org/fc",
              "extract": "microVM hypervisor"}],
            "test",
        )
        result = agent.research("How do microVMs isolate workloads?",
                                log=lambda *a: None)
        self.assertTrue(result["filename"].endswith(".md"))
        # A "new sandbox" = a new agent over the same notebook directory.
        agent2 = ResearchAgent(self.notebook, FakeLLM(), sandbox_name="demo-b")
        answer = agent2.ask("microVM isolation trade-off?", log=lambda *a: None)
        self.assertEqual(answer["cited"], [result["filename"]])
        self.assertEqual(len(self.notebook.list_notes()), 2)

    def test_parse_wikipedia(self):
        payload = {"query": {"pages": {
            "2": {"title": "MicroVM", "index": 2, "extract": "A microVM is..."},
            "1": {"title": "Firecracker (software)", "index": 1,
                  "extract": "Firecracker is..."},
            "3": {"title": "Empty", "index": 3, "extract": ""},
        }}}
        sources = parse_wikipedia(payload)
        self.assertEqual([s["title"] for s in sources],
                         ["Firecracker (software)", "MicroVM"])
        self.assertTrue(sources[0]["url"].endswith("Firecracker_(software)"))


if __name__ == "__main__":
    unittest.main()
