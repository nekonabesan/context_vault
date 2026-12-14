import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from local_docs_mcp.config import Source
from local_docs_mcp.indexer import index_source, split_markdown


class FakeQdrant:
    def __init__(self) -> None:
        self.points = {}
        self.created = False

    def collection_exists(self, collection: str) -> bool:
        return self.created

    def create_collection(self, **kwargs) -> None:
        self.created = True

    def scroll(self, **kwargs):
        return list(self.points.values()), None

    def delete(self, points_selector, **kwargs) -> None:
        for point_id in points_selector:
            self.points.pop(point_id, None)

    def upsert(self, points, **kwargs) -> None:
        for point in points:
            self.points[point.id] = SimpleNamespace(id=point.id, payload=point.payload)


class FakeEmbeddings:
    def __init__(self) -> None:
        self.calls = 0
        self.embeddings = self

    def create(self, **kwargs):
        self.calls += 1
        return SimpleNamespace(
            data=[
                SimpleNamespace(embedding=[float(index), 1.0])
                for index, _ in enumerate(kwargs["input"])
            ]
        )


class IndexerTests(unittest.TestCase):
    def test_split_markdown_tracks_headings_and_keeps_fenced_code(self):
        content = """# Guide
## Setup
Text before the example.
```python
# This is code, not a heading
~~~ still part of the Python example
print("hello")
```
### Details
More text.
"""
        chunks = split_markdown(content, 1000)

        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0]["headings"], {1: "Guide", 2: "Setup"})
        self.assertIn(
            "```python\n# This is code, not a heading\n"
            "~~~ still part of the Python example\nprint(\"hello\")\n```",
            chunks[0]["content"],
        )
        self.assertEqual(chunks[1]["headings"], {1: "Guide", 2: "Setup", 3: "Details"})

    def test_index_source_is_incremental_and_removes_deleted_documents(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            repository = Path(temporary_directory)
            docs = repository / "docs"
            docs.mkdir()
            document = docs / "guide.md"
            document.write_text("# Guide\n\nFirst version.", encoding="utf-8")
            source = Source("example", "unused", "docs", "1.0")
            client = FakeQdrant()
            embeddings = FakeEmbeddings()

            first = index_source(source, repository, client, embeddings, "docs", "model")
            second = index_source(source, repository, client, embeddings, "docs", "model")
            self.assertEqual(first["changed"], 1)
            self.assertEqual(second["changed"], 0)
            self.assertEqual(embeddings.calls, 1)

            document.write_text("# Guide\n\nUpdated version.", encoding="utf-8")
            updated = index_source(source, repository, client, embeddings, "docs", "model")
            self.assertEqual(updated["changed"], 1)
            self.assertEqual(len(client.points), 1)

            document.unlink()
            deleted = index_source(source, repository, client, embeddings, "docs", "model")
            self.assertEqual(deleted["files"], 0)
            self.assertEqual(deleted["deleted_chunks"], 1)
            self.assertEqual(client.points, {})

    def test_index_source_rejects_document_directory_outside_repository(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            repository = root / "repository"
            repository.mkdir()
            (root / "outside").mkdir()

            with self.assertRaises(ValueError):
                index_source(
                    Source("example", "unused", "../outside", "1.0"),
                    repository,
                    FakeQdrant(),
                    FakeEmbeddings(),
                    "docs",
                    "model",
                )


if __name__ == "__main__":
    unittest.main()
