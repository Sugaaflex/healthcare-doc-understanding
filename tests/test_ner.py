from hdu.ner import LABELS, DictionaryNER, bio_to_spans, spans_to_bio
from hdu.preprocess import preprocess


def test_bio_vocabulary_is_2k_plus_1():
    assert len(LABELS) == 13 and LABELS[0] == "O"


def test_spans_to_bio_and_back():
    t = "Reports chest pain and fever."
    prep = preprocess(t)
    spans = [(8, 18, "SYMPTOM"), (23, 28, "SYMPTOM")]
    tags = spans_to_bio(prep, spans)
    assert tags[1:3] == ["B-SYMPTOM", "I-SYMPTOM"]
    back, illegal = bio_to_spans(prep, tags)
    assert back == spans and illegal == 0


def test_illegal_transition_is_counted_and_repaired():
    prep = preprocess("Reports pain.")
    tags = ["O", "I-SYMPTOM", "O"]                       # O -> I-SYMPTOM is illegal
    spans, illegal = bio_to_spans(prep, tags)
    assert illegal == 1 and spans == [(8, 12, "SYMPTOM")]


def test_span_never_crosses_sentence_boundary():
    prep = preprocess("No cough. Pain.")
    tags = ["O", "B-SYMPTOM", "O", "I-SYMPTOM", "O"]
    spans, illegal = bio_to_spans(prep, tags)
    assert len(spans) == 2 and illegal == 1


def test_dictionary_longest_match_case_insensitive():
    d = DictionaryNER({("chest",): "SYMPTOM", ("chest", "pain"): "SYMPTOM", ("ecg",): "TEST"})
    spans, _ = d.predict(preprocess("Chest pain. ECG."))
    assert spans == [(0, 10, "SYMPTOM"), (12, 15, "TEST")]


def test_dictionary_ignores_headings():
    d = DictionaryNER({("plan",): "TREATMENT"})
    assert d.predict(preprocess("PLAN: rest."))[0] == []
