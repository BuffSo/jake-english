import json
from pathlib import Path

from je_server.chunks import check
from je_server.models import Roleplay, ScriptLine

CONTRACT = Path(__file__).resolve().parents[2] / "contract"


def test_roleplay_example_matches_model():
    raw = json.loads((CONTRACT / "roleplay.json").read_text(encoding="utf-8"))
    assert Roleplay.model_validate(raw).model_dump(mode="json") == raw


def test_user_line_example_matches_model():
    raw = json.loads((CONTRACT / "line-user.json").read_text(encoding="utf-8"))
    assert ScriptLine.model_validate(raw).model_dump(mode="json") == raw


def test_user_line_example_passes_three_line_checks():
    from je_server.threeline import check

    line = ScriptLine.model_validate_json((CONTRACT / "line-user.json").read_text(encoding="utf-8"))
    assert check(line.text, line.three) == []


def test_summary_example_has_the_engine_shape():
    raw = json.loads((CONTRACT / "summary.json").read_text(encoding="utf-8"))
    assert set(raw) == {"say", "lines"}
    for l in raw["lines"]:
        assert set(l) == {"line", "tries", "first"} and ScriptLine.model_validate(l["line"]).model_dump(mode="json") == l["line"]
        for t in l["tries"]:
            assert set(t) == {"n", "mode", "heard", "followed", "issues", "point_ko"}
            assert all(set(i) == {"target", "heard", "say_ko"} for i in t["issues"])


def test_past_example_has_the_engine_shape():
    raw = json.loads((CONTRACT / "past.json").read_text(encoding="utf-8"))
    assert set(raw) == {"items"} and all(set(i) == {"group", "title_ko", "first", "latest"} for i in raw["items"])


def test_talks_example_has_the_engine_shape():
    raw = json.loads((CONTRACT / "talks.json").read_text(encoding="utf-8"))
    assert set(raw) == {"items"}
    assert all(set(i) == {"id", "title", "first", "created", "turns", "recordings", "saved"} for i in raw["items"])
    assert any(i["title"] for i in raw["items"]) and any(i["title"] is None for i in raw["items"])


def test_talk_name_limit_is_the_contract_one():
    # the app turns 「저장」 off past the same limit (`app/src/flow/talkHistory.ts`), so a name it sends is not a 422
    from je_server.talk_history import NAME_MAX

    assert json.loads((CONTRACT / "talk-name.json").read_text(encoding="utf-8")) == {"max": NAME_MAX}


def test_saved_example_has_the_engine_shape():
    raw = json.loads((CONTRACT / "saved.json").read_text(encoding="utf-8"))
    assert set(raw) == {"items"}
    # `chunk` comes only on a sentence that has a key chunk (key-chunk spec 3), a piece of its text
    assert all(set(i) - {"chunk"} == {"key", "rp_id", "idx", "speaker", "text", "title_ko", "at"} for i in raw["items"])
    assert any("chunk" in i for i in raw["items"]) and all(check(i["text"], i["chunk"]) == i["chunk"] for i in raw["items"] if "chunk" in i)


def test_home_topics_example_has_the_engine_shape():
    # situation-topics final review: the app draws the topic and list buttons from /home's `topics`
    from je_server.topics import public

    raw = json.loads((CONTRACT / "home-topics.json").read_text(encoding="utf-8"))
    [real, *_] = [t for t in public() if t["picks"]]
    assert set(raw) == {"topics"}
    for t in raw["topics"]:
        assert set(t) == set(real) and all(set(p) == set(real["picks"][0]) for p in t["picks"])


def test_home_video_example_names_what_home_gives(client, settings):
    # spec home-ryan-video: the app decides by these names whether Ryan talks in a video
    raw = json.loads((CONTRACT / "home-video.json").read_text(encoding="utf-8"))
    settings.assets_dir.mkdir(parents=True)
    (settings.assets_dir / "ryan-still.png").write_bytes(b"png")
    (settings.data_dir / "videos").mkdir(parents=True)
    for n in ("open-1.mp4", "open-2.mp4", "open-3.mp4", "again.mp4"):
        (settings.data_dir / "videos" / n).write_bytes(b"mp4")
    home = client.get("/home").json()

    def plain(paths):
        return {name: path.split("?v=")[0] for name, path in paths.items()}

    assert set(raw) == {"images", "videos"}
    assert plain(raw["images"]) == plain({"still": home["images"]["still"]})
    assert plain(raw["videos"]) == plain(home["videos"])


def test_resume_example_has_the_engine_shape():
    raw = json.loads((CONTRACT / "resume.json").read_text(encoding="utf-8"))["resume"]
    assert set(raw) == {"roleplay", "at", "progress", "said", "ended"} and set(raw["progress"]) == {"no", "total"}
    assert Roleplay.model_validate(raw["roleplay"]).model_dump(mode="json") == raw["roleplay"]
    assert raw["said"] and all(set(s) == {"idx", "heard", "n"} for s in raw["said"])


def test_talk_example_matches_model():
    raw = json.loads((CONTRACT / "talk.json").read_text(encoding="utf-8"))
    assert Roleplay.model_validate(raw).model_dump(mode="json") == raw
    assert raw["kind"] == "talk"
    assert [l["kind"] for l in raw["lines"]] == ["reply", "ask", "help", "turn", "reply", "turn", "reply", "fix"]


def test_records_from_before_read_as_roleplays():
    raw = json.loads((CONTRACT / "roleplay.json").read_text(encoding="utf-8"))
    del raw["kind"]
    for l in raw["lines"]:
        for k in ("parts", "heard_upto", "fix", "hint"):
            del l[k]
    rp = Roleplay.model_validate(raw)
    assert rp.kind == "roleplay"
    assert all(l.parts is None and l.heard_upto is None and l.fix is None and l.hint is None for l in rp.lines)


def test_talk_events_example_has_the_engine_types():
    events = [json.loads(l) for l in (CONTRACT / "talk-events.ndjson").read_text(encoding="utf-8").splitlines() if l]
    assert {e["type"] for e in events} == {"heard", "text", "reply", "audio", "error", "done"}
    keys = {"heard": {"type", "text", "n", "idx", "korean"}, "reply": {"type", "idx", "kind", "parts"},
            "done": {"type", "idx"}}
    for e in events:
        if e["type"] in keys:
            # a reply that gives me a sentence to say carries it (spec talk-say-it 2); others keep their keys
            extra = {"say"} if e["type"] == "reply" and "say" in e else set()
            assert set(e) == keys[e["type"]] | extra
    says = [e["say"] for e in events if e["type"] == "reply" and "say" in e]
    # a say may carry the key chunk (spec key-chunk 2): a piece of its own text
    assert says and all(set(s) - {"chunk"} == {"idx", "text", "parts"} and s["parts"] for s in says)
    assert any(s.get("chunk") for s in says)
    assert all(check(s["text"], s["chunk"]) == s["chunk"] for s in says if "chunk" in s)
    assert all(set(p) == {"text", "audio"} for s in says for p in s["parts"])
    assert next(e for e in events if e["type"] == "heard")["korean"] is False
    # inside a free talk Ryan speaks English only: its errors say a fixed English line (spec free-talk-design 3)
    from je_server.phrases import TALK_PHRASES

    error = next(e for e in events if e["type"] == "error")
    assert error["say"]["text"] == TALK_PHRASES[error["code"]]


def test_talk_end_example_has_the_engine_shape():
    raw = json.loads((CONTRACT / "talk-end.json").read_text(encoding="utf-8"))
    assert set(raw) == {"items", "say", "sohee"} and raw["say"] is None and raw["items"]
    assert isinstance(raw["sohee"], int) and raw["sohee"] >= 0  # Sohee chances used (spec free-talk-design 9)
    for item in raw["items"]:
        assert set(item) == {"line", "rec"}
        assert ScriptLine.model_validate(item["line"]).model_dump(mode="json") == item["line"]
        if "chunk" in item["line"]:  # a piece of the fixed sentence (key-chunk spec 3)
            assert check(item["line"]["text"], item["line"]["chunk"]) == item["line"]["chunk"]


def test_a_lines_given_is_in_its_json_only_when_set():
    # only my turns said from Sohee's full sentence have it (spec free-talk-design 9), so the examples' lines, and the
    # app's line keys, stay without it
    line = ScriptLine(idx=1, speaker="user", text="I want home.", kind="turn")
    assert "given" not in line.model_dump(mode="json") and '"given"' not in line.model_dump_json()
    helped = line.model_copy(update={"given": "I went home."})
    assert helped.model_dump(mode="json")["given"] == "I went home."
    assert ScriptLine.model_validate_json(helped.model_dump_json()) == helped


def test_a_lines_dropped_is_in_its_json_only_when_set():
    # only a turn said again and Ryan's reply to it have it (spec talk-resay 3), so the examples' lines stay without it
    line = ScriptLine(idx=1, speaker="user", text="I want home.", kind="turn")
    assert "dropped" not in line.model_dump(mode="json") and '"dropped"' not in line.model_dump_json()
    gone = line.model_copy(update={"dropped": True})
    assert gone.model_dump(mode="json")["dropped"] is True
    assert ScriptLine.model_validate_json(gone.model_dump_json()) == gone


def test_a_lines_given_by_is_in_its_json_only_when_ryan():
    # Sohee's full sentence is the default (spec talk-say-it 4): the examples' lines and older records stay without it
    line = ScriptLine(idx=1, speaker="user", text="I want home.", kind="turn", given="I went home.")
    assert line.given_by == "sohee"
    assert "given_by" not in line.model_dump(mode="json") and '"given_by"' not in line.model_dump_json()
    by_ryan = line.model_copy(update={"given_by": "ryan"})
    assert by_ryan.model_dump(mode="json")["given_by"] == "ryan"
    assert ScriptLine.model_validate_json(by_ryan.model_dump_json()) == by_ryan


def test_a_lines_chunk_is_in_its_json_only_when_set():
    # only a sentence to say and a corrected sentence have it (spec key-chunk-design 3), so the examples' lines stay without it
    line = ScriptLine(idx=1, speaker="ryan", text="I'm thinking of going camping.", kind="say")
    assert "chunk" not in line.model_dump(mode="json") and '"chunk"' not in line.model_dump_json()
    painted = line.model_copy(update={"chunk": "I'm thinking of"})
    assert painted.model_dump(mode="json")["chunk"] == "I'm thinking of"
    assert ScriptLine.model_validate_json(painted.model_dump_json()) == painted


def test_chunk_paint_cases_hold_on_the_server():
    # the app reads the same file (app/src/ui/chunkText.test.ts): both paint the first exact place
    cases = json.loads((CONTRACT / "chunk-paint.json").read_text(encoding="utf-8"))
    assert cases
    for c in cases:
        piece = check(c["sentence"], c["chunk"])
        assert piece == c["piece"], c
        if piece is not None:
            assert c["sentence"].find(piece) == c["at"], c
        else:
            assert c["at"] is None, c
