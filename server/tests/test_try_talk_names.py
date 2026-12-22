"""scripts/try_talk_names.py: a run costs money, so each talk is at most one request (no network here)."""
import importlib.util
import sys
from pathlib import Path

import httpx2
import pytest

from je_server.claude import HAIKU, ClaudeUnavailable

_path = Path(__file__).resolve().parent.parent / "scripts" / "try_talk_names.py"
_spec = importlib.util.spec_from_file_location("try_talk_names", _path)
tn = importlib.util.module_from_spec(_spec)
sys.modules["try_talk_names"] = tn
_spec.loader.exec_module(tn)

pytestmark = pytest.mark.anyio


async def test_a_failed_call_is_not_sent_again():
    sent = []

    def fail(request):
        sent.append(request)
        return httpx2.Response(500, headers={"retry-after-ms": "1"}, json={})

    claude = tn.make_claude("not-a-key", HAIKU, http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(fail)))
    with pytest.raises(ClaudeUnavailable):
        await claude.name_talk("Me: Hi.")
    assert len(sent) == 1
