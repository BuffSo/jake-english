from je_server.chunks import check

S = "I'm thinking of going camping this weekend."


def test_check_returns_the_piece():
    assert check(S, "I'm thinking of") == "I'm thinking of"


def test_check_keeps_the_sentences_letters():
    assert check(S, "i’m Thinking of") == "I'm thinking of"
    assert check("I really like drinking coffee.", " really like drinking. ") == "really like drinking"


def test_check_needs_word_edges():
    assert check(S, "m thinking of") is None
    assert check(S, "thinking of go") is None


def test_check_counts_words():
    assert check(S, "thinking") is None
    assert check("Could you tell me how to get to the station?", "Could you tell me how to get") is None  # 7 words
    assert check(S, "going camping") == "going camping"


def test_check_refuses_the_whole_sentence_or_none():
    assert check("Sounds good to me.", "Sounds good to me") is None
    assert check(S, "") is None and check(S, None) is None
    assert check(S, "I'm planning to") is None


def test_check_returns_none_when_the_app_would_paint_another_place():
    # the app paints the first exact occurrence (even inside a word), so the server only returns a piece that is it
    assert check("I bought a lottery ticket, and it cost a lot.", "a lot") is None


def test_check_walks_past_an_edge_failure_to_the_first_exact_piece():
    # "pizzA LOTs" matches only case-folded and fails the edge test; the later "a lot" is the first exact one
    assert check("Try pizzA LOTs and eat a lot.", "a lot") == "a lot"


def test_check_keeps_the_curly_apostrophe_of_the_sentence():
    assert check("I’m thinking of going camping.", "I'm thinking of") == "I’m thinking of"


def test_check_refuses_a_chunk_across_a_sentence_end():
    two = "Thank you so much. I'd like a coffee, please."
    assert check(two, "so much. I'd like") is None
    assert check(two, "much. I'd") is None
    assert check(two, "I'd like a coffee") == "I'd like a coffee"
    assert check("Wait, what? Really?", "what? Really") is None
