import pytest

from app.services.chunking import chunk_text


def test_empty_or_whitespace_returns_empty_list():
    assert chunk_text("") == []
    assert chunk_text("   \n\n  ") == []


def test_short_text_returns_single_chunk():
    text = "Ders iptal kuralları 12 saat kuralına tabidir."
    assert chunk_text(text, chunk_size=500, overlap=50) == [text]


def test_paragraphs_are_grouped_up_to_chunk_size():
    p1 = "Birinci paragraf kısa bir açıklamadır."
    p2 = "İkinci paragraf da kısa bir açıklamadır."
    p3 = "Üçüncü paragraf ayrı bir chunk oluşturacak kadar uzun."
    text = f"{p1}\n\n{p2}\n\n{p3}"

    chunks = chunk_text(text, chunk_size=100, overlap=20)
    assert len(chunks) == 2
    assert chunks[0] == f"{p1}\n\n{p2}"
    assert chunks[1] == p3


def test_long_single_paragraph_splits_with_overlap():
    para = " ".join(f"kelime{i}" for i in range(60))
    chunks = chunk_text(para, chunk_size=120, overlap=30)

    assert len(chunks) > 2
    assert all(len(c) <= 120 for c in chunks)
    # Consecutive chunks should share overlapping content
    overlap_tail = chunks[0].split()[-1]
    assert overlap_tail in chunks[1]


def test_invalid_parameters_raise_value_error():
    with pytest.raises(ValueError):
        chunk_text("merhaba", chunk_size=0, overlap=0)
    with pytest.raises(ValueError):
        chunk_text("merhaba", chunk_size=100, overlap=-1)
    with pytest.raises(ValueError):
        chunk_text("merhaba", chunk_size=100, overlap=100)
