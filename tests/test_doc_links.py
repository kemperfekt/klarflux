from pathlib import Path

from tools.check_doc_links import broken_links, link_targets, unmapped_documents


def test_repository_has_no_broken_relative_links() -> None:
    assert broken_links() == []


def test_documentation_map_links_every_document() -> None:
    assert unmapped_documents() == []


def test_link_targets_skip_external_links_anchors_and_code_fences() -> None:
    text = "\n".join(
        [
            "[a](a.md) [b](https://example.com) [c](#anchor) [d](d.md#part)",
            "```",
            "[e](e.md)",
            "```",
        ]
    )
    assert link_targets(text) == [(1, "a.md"), (1, "d.md")]


def test_broken_link_is_reported_with_file_and_line(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "a.md").write_text("ok [x](b.md)\n[y](missing.md)\n", encoding="utf-8")
    (tmp_path / "docs" / "b.md").write_text("# B\n", encoding="utf-8")
    assert broken_links(tmp_path) == ["docs/a.md:2: broken link to missing.md"]


def test_document_missing_from_map_is_reported(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "README.md").write_text("[a](a.md)\n", encoding="utf-8")
    (tmp_path / "docs" / "a.md").write_text("# A\n", encoding="utf-8")
    (tmp_path / "docs" / "b.md").write_text("# B\n", encoding="utf-8")
    assert unmapped_documents(tmp_path) == ["docs/b.md is not linked from docs/README.md"]


def test_document_linked_from_a_mapped_folder_index_counts_as_mapped(tmp_path: Path) -> None:
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / "docs" / "README.md").write_text("[ADRs](adr/README.md)\n", encoding="utf-8")
    (tmp_path / "docs" / "adr" / "README.md").write_text("[1](0001.md)\n", encoding="utf-8")
    (tmp_path / "docs" / "adr" / "0001.md").write_text("# 1\n", encoding="utf-8")
    assert unmapped_documents(tmp_path) == []
