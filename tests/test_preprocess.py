from hdu.preprocess import preprocess


def test_token_map_is_reversible():
    text = "No fever. Cough persists.\nTemp 37.5 C; X-ray ordered (urgent)."
    prep = preprocess(text)
    assert all(text[t.start:t.end] == t.text for t in prep.tokens)


def test_numbers_hyphens_and_units_kept_whole():
    toks = [t.text for t in preprocess("Chest X-ray at 37.5 C").tokens]
    assert "X-ray" in toks and "37.5" in toks


def test_headings_are_not_sentences_of_content_and_flag_tokens():
    prep = preprocess("ASSESSMENT: No fever.\nPLAN\nECG planned.")
    heads = [t.text for t in prep.tokens if t.in_heading]
    assert heads == ["ASSESSMENT", ":", "PLAN"]
    assert [s.name for s in prep.sections] == ["ASSESSMENT", "PLAN"]


def test_semicolon_and_period_split_sentences():
    t = "Biopsy planned; rest advised."
    prep = preprocess(t)
    assert [t[s.start:s.end] for s in prep.sentences] == ["Biopsy planned;", "rest advised."]


def test_decimal_point_does_not_split_sentence():
    t = "Temp 37.5 today. Stable."
    prep = preprocess(t)
    assert len(prep.sentences) == 2


def test_section_assigned_to_tokens():
    prep = preprocess("PLAN: ECG planned.")
    ecg = next(t for t in prep.tokens if t.text == "ECG")
    assert ecg.section == "PLAN"
