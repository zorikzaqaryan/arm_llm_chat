import uuid

import pytest

from adapters.db.lexical import PostgresLexicalIndex
from adapters.qdrant_lexical import ReferenceAndSparseIndex
from application.sparse import PREFIX_MARK, SparseEncoder, token_id
from domain.errors import ScopeMissing
from domain.models import AuthorizedScope, SearchHit, SparseVector

ENC = SparseEncoder()


def as_dict(v: SparseVector) -> dict[int, float]:
    return dict(zip(v.indices, v.values, strict=True))


def test_token_ids_are_stable_uint32():
    assert token_id("օրենք") == token_id("օրենք")
    assert token_id("օրենք") != token_id(PREFIX_MARK + "օրենք")
    assert 0 <= token_id("ապահովագրություն") < 2**32
    assert token_id("abc") == 0x63906248  # blake2b(digest_size=4); must never change between releases


def test_vectors_are_sorted_unique_and_positive():
    v = ENC.encode_document("Ապահովագրական պայմանագիրը կնքվում է գրավոր։ Պայմանագիրը ուժի մեջ է մտնում։")
    assert list(v.indices) == sorted(set(v.indices))
    assert all(x > 0 for x in v.values)


def test_stopwords_and_single_letters_are_dropped():
    counts, length = ENC.document_terms("և այն է որ ա պայմանագիր")
    assert set(counts) == {"պայմանագիր", PREFIX_MARK + "պայմա"}
    assert length == 1


def test_inflected_query_matches_document_through_the_prefix_token():
    doc = as_dict(ENC.encode_document("Պայմանագիրը կնքվում է գրավոր"))
    query = as_dict(ENC.encode_query("պայմանագրի ժամկետը"))
    shared = set(doc) & set(query)
    assert shared == {token_id(PREFIX_MARK + "պայմա")}
    assert query[token_id(PREFIX_MARK + "պայմա")] == ENC.prefix_weight
    assert query[token_id("պայմանագրի")] == 1.0


def test_query_prefix_only_for_long_words():
    query = as_dict(ENC.encode_query("հարկի"))  # five letters: exact word only, as in the FTS branch
    assert set(query) == {token_id("հարկի")}


def test_references_keep_the_full_token_and_its_parts():
    counts, _ = ENC.document_terms("Համաձայն ՀՕ-63-Ն օրենքի 12.3 կետի")
    assert {"հօ-63-ն", "հօ", "63", "12.3", "12", "3"} <= set(counts)
    assert "ն" not in counts  # one-letter part
    assert not any(t.startswith(PREFIX_MARK + "հօ") for t in counts)  # no prefix for references


def test_bm25_saturation_and_length_normalisation():
    once = as_dict(ENC.encode_document("վարկ " + "բանկ " * 50))[token_id("վարկ")]
    twice = as_dict(ENC.encode_document("վարկ վարկ " + "բանկ " * 49))[token_id("վարկ")]
    assert once < twice < 2 * once
    short = as_dict(ENC.encode_document("վարկ բանկ"))[token_id("վարկ")]
    assert short > once  # same tf, shorter document weighs more
    assert short < ENC.k1 + 1


def test_fingerprint_tracks_document_side_parameters_only():
    assert SparseEncoder(prefix_weight=0.3).fingerprint == ENC.fingerprint
    assert SparseEncoder(query_prefix_min_len=7).fingerprint == ENC.fingerprint
    assert SparseEncoder(avg_length=200).fingerprint != ENC.fingerprint
    assert SparseEncoder(prefix_lens=(4,)).fingerprint != ENC.fingerprint


def test_multiple_prefix_lengths():
    enc = SparseEncoder(prefix_lens=(5, 7))
    counts, _ = enc.document_terms("ապահովագրական պայման")
    assert {PREFIX_MARK + "ապահո", PREFIX_MARK + "ապահովա", PREFIX_MARK + "պայմա"} <= set(counts)
    assert PREFIX_MARK + "պայման" not in counts
    query = as_dict(enc.encode_query("պայմանը ապահովագրության"))
    assert token_id(PREFIX_MARK + "պայմա") in query and token_id(PREFIX_MARK + "պայմանը") not in query
    assert token_id(PREFIX_MARK + "ապահովա") in query


def test_empty_query_encodes_to_nothing():
    assert ENC.encode_query("և է որ").indices == ()


def test_reference_only_postgres_mode():
    idx = PostgresLexicalIndex(engine=None, trigram_words=0, fts=False, min_ref_len=3)
    a = idx.analyze("Ի՞նչ է ասում ՀՕ-63-Ն օրենքի 5 հոդվածը «պարտադիր ապահովագրություն»")
    assert a["fts"] == [] and a["trigram"] == []
    assert a["refs"] == ["հօ-63-ն", "պարտադիր ապահովագրություն"]  # "5" is left to the sparse branch


class _Fixed:
    def __init__(self, ids: list[uuid.UUID]) -> None:
        self.ids = ids

    def search(self, scope, query, limit):
        return [SearchHit(cid, i, 1.0, "x") for i, cid in enumerate(self.ids[:limit], 1)]


def _scope() -> AuthorizedScope:
    return AuthorizedScope(uuid.uuid4(), uuid.uuid4(), frozenset({uuid.uuid4()}), 1)


def test_references_outrank_sparse_hits_at_equal_rank():
    a, b, c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    idx = ReferenceAndSparseIndex(_Fixed([a, b]), _Fixed([c]))
    hits = idx.search(_scope(), "q", 10)
    assert [h.chunk_id for h in hits] == [c, a, b]
    assert [h.rank for h in hits] == [1, 2, 3] and {h.branch for h in hits} == {"lexical"}
    assert [h.chunk_id for h in idx.search(_scope(), "q", 2)] == [c, a]


def test_unselective_references_are_ignored():
    """A year such as 2009 matches hundreds of chunks in no useful order; it must not displace word matches."""
    good, noise = uuid.uuid4(), [uuid.uuid4() for _ in range(3)]
    idx = ReferenceAndSparseIndex(_Fixed([good]), _Fixed(noise))
    assert [h.chunk_id for h in idx.search(_scope(), "2009 թ. նախադեպ", 3)] == [good]
    assert idx.search(_scope(), "ՀՕ-122-Ն", 10)[0].chunk_id == noise[0]  # fewer hits than the limit: used


def test_combined_index_requires_scope_and_skips_empty_scope():
    idx = ReferenceAndSparseIndex(_Fixed([uuid.uuid4()]), _Fixed([]))
    with pytest.raises(ScopeMissing):
        idx.search({"workspace_id": "x"}, "q", 5)  # type: ignore[arg-type]
    empty = AuthorizedScope(uuid.uuid4(), uuid.uuid4(), frozenset(), 1)
    assert idx.search(empty, "q", 5) == []
