from pathlib import Path

from adapters.corpus import corpus_files, import_title
from domain.text import text_sha256


def test_text_hash_ignores_layout_but_not_content():
    base = text_sha256(["Վճարը և տույժը՝ 10 000 դրամ։", "Էջ 2"])
    assert base == text_sha256(["ՎՃԱՐԸ  եւ\nտույժը՝ 10\u00a0000 դրամ։\nԷջ 2"])
    assert base != text_sha256(["Վճարը և տույժը՝ 10 001 դրամ։", "Էջ 2"])
    assert text_sha256(["", " \n\u200b"]) is None


def test_import_title_keeps_the_folder_that_distinguishes_files():
    assert import_title(Path("Նախադեպեր/Նախադեպեր 2009/N 1.pdf")) == "Նախադեպեր 2009 — N 1.pdf"
    assert import_title(Path("KB/file.pdf")) == "file.pdf"
    assert import_title(Path("file.pdf")) == "file.pdf"
    assert len(import_title(Path("KB/Կանոնակարգեր") / ("ա" * 216 + ".pdf"))) == 235  # official titles are this long
    long = "ա" * 245 + ".pdf"
    assert import_title(Path("KB/Կանոնակարգեր") / long) == long


def test_corpus_files_are_recursive_and_skip_hidden(tmp_path):
    for rel in ("a/b/x.PDF", "a/y.docx", ".hidden/z.pdf", "a/.DS_Store", "a/notes.txt"):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")
    assert [str(p.relative_to(tmp_path)) for p in corpus_files(tmp_path)] == ["a/b/x.PDF", "a/y.docx"]
