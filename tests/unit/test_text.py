from domain.text import armenian_ratio, clean_source_text, lexical_text, retrieval_text, split_sentences, words


def test_armenian_full_stop_is_a_boundary():
    assert split_sentences("Առաջին նախադասություն։ Երկրորդը։") == ["Առաջին նախադասություն։", "Երկրորդը։"]


def test_ascii_colon_used_as_full_stop_is_a_boundary():
    text = "Պայմանագիրը կնքվում է մեկ տարով: Վճարը կատարվում է ամսական:"
    assert len(split_sentences(text)) == 2


def test_sentence_ending_with_number_and_colon():
    assert len(split_sentences("Գումարը կազմում է 500: Ժամկետը 10 օր է:")) == 2


def test_question_and_exclamation_marks_inside_words_do_not_split():
    text = "Ինչպե՞ս է կոչվում օրենքը և ո՞վ է այն ընդունել։ Ա՜խ, ինչ գեղեցիկ է։"
    sentences = split_sentences(text)
    assert sentences == ["Ինչպե՞ս է կոչվում օրենքը և ո՞վ է այն ընդունել։", "Ա՜խ, ինչ գեղեցիկ է։"]


def test_abbreviations_numbering_and_times_are_not_boundaries():
    text = "Ընդունվել է 2010 թ. մայիսի 18-ին, ժամը 10:30-ին. 1. Առաջին կետ։"
    assert split_sentences(text) == [text]


def test_numbered_clauses_stay_with_their_sentence():
    text = "1) առաջին պայմանը, 2) երկրորդ պայմանը։ 3. Երրորդ կետ։"
    assert split_sentences(text) == ["1) առաջին պայմանը, 2) երկրորդ պայմանը։", "3. Երրորդ կետ։"]


def test_source_cleanup_is_conservative_and_nfc():
    decomposed = "e\u0301 \u00a0 text\u200b"
    assert clean_source_text(decomposed) == "\u00e9 text"


def test_retrieval_text_joins_hyphenated_line_breaks_and_wraps():
    text = "ապահովագրու-\nթյան պայմանագիր\nկնքելիս\n\nՆոր պարբերություն"
    assert retrieval_text(text) == "ապահովագրության պայմանագիր կնքելիս\n\nՆոր պարբերություն"


def test_legitimate_identifier_hyphens_are_kept():
    assert "ՀՕ-63-Ն" in retrieval_text("Համար ՀՕ-63-Ն")


def test_lexical_text_normalizes_intonation_case_and_ech_yiwn():
    assert lexical_text("Ինչպե՞ս ԵՎ և եւ") == "ինչպես եվ եվ եվ"


def test_words_keep_identifiers():
    assert "հօ-63-ն" in words("Օրենք ՀՕ-63-Ն")


def test_armenian_ratio_tolerates_numbers_and_latin():
    assert armenian_ratio("12345") == 0.0
    assert armenian_ratio("Hello Հայաստան") > 0.5
