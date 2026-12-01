"""The same-sound share of a free-talk turn's two transcripts (spec docs/superpowers/specs/2026-12-01-talk-polish-design.md
1). Every sentence here is made up."""
from je_server.mixed import KNOWN_MIN, SAME_SOUND, known_share, romanized, same_sound


def test_romanized_reads_korean_words_whisper_wrote_in_latin():
    assert [romanized(w) for w in ("japchae", "naengmyeon", "gamjatang", "Jeonju", "tteokbokki")] == \
        ["잡채", "냉면", "감자탕", "전주", "떡보끼"]


def test_romanized_keeps_the_consonant_before_w():
    # PR #89 review: the consonant run took the w with it, and both letters were lost (gwa read as 아)
    assert romanized("Gwangju") == "광주" and romanized("gwa") == "과"


def test_romanized_without_a_vowel_is_empty():
    assert romanized("hmm") == "" and romanized("") == ""


def test_romanized_never_raises_on_odd_spellings():
    # whisper may write any name; a word the rules cannot read must not stop a turn
    for word in ("Wuhan", "wuss", "Ngozi", "Strengths", "aaa", "yyy", "x"):
        assert isinstance(romanized(word), str)


def test_english_written_in_hangul_is_the_same_sound():
    assert same_sound("I went to the market.", "아이 웬트 투 더 마켓") >= SAME_SOUND


def test_latin_words_with_a_korean_dish_are_the_same_sound():
    assert same_sound("I ate gamjatang for lunch.", "I ate 감자탕 for lunch.") >= SAME_SOUND


def test_a_translated_korean_question_is_not():
    assert same_sound("How do you say I went to the river?", "강가에 갔다는 말은 어떻게 해요?") < SAME_SOUND
    assert same_sound("What does piece of cake mean?", "피스 오브 케이크가 무슨 뜻이에요?") < SAME_SOUND


def test_a_korean_question_quoting_a_long_phrase_is_not():
    # PR #89 review: the quoted phrase takes most of the Korean transcript (0.62 against a bar of 0.6)
    assert same_sound("I'm looking forward to it. What does this mean?",
                      "I'm looking forward to it 이거 무슨 뜻이에요?") < SAME_SOUND


def test_one_english_word_in_long_korean_is_not():
    assert same_sound("Ryan.", "라이언이 말한 게 너무 빨라서 하나도 못 알아들었어요") < SAME_SOUND


def test_same_sound_empty_sides():
    assert same_sound("-", "다시 할게요") == 0.0 and same_sound("I see.", "...") == 0.0


def test_same_sound_contractions():
    assert same_sound("I'm fine, I don’t mind.", "아임 파인 아이 돈트 마인드") >= SAME_SOUND


def test_reading_never_raises(monkeypatch):
    from je_server import hangul

    def broken(word):
        raise KeyError(word)

    monkeypatch.setattr(hangul, "reading", broken)
    assert 0.0 <= same_sound("I went home.", "아이 웬트 홈") <= 1.0


def test_known_share_counts_dictionary_words():
    # Korean whisper wrote in romanization instead of translating has no English words, though its sounds match the
    # Korean pass (final review): the turn must stay Korean
    assert known_share("Jal moreugesseoyo.") == 0.0 and known_share("-") == 0.0
    assert known_share("I ate gamjatang for lunch.") == 0.8 > KNOWN_MIN
    assert known_share("Ne, majayo.") == 0.5 and not known_share("Ne, majayo.") > KNOWN_MIN
