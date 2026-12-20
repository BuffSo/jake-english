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
