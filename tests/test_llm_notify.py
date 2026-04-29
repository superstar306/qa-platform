import pytest

from fakes import FakeHttp
from qa_platform.llm.gateway import GatewayLlm, complete_json
from qa_platform.notify.slack import ConsoleNotifier, SlackNotifier, notifier_from


class StubLlm:
    def __init__(self, reply):
        self.reply = reply

    def complete(self, system, prompt):
        return self.reply


def test_gateway_sends_chat_request():
    http = FakeHttp({"/v1/chat/completions": {"choices": [{"message": {"content": "hi"}}]}})
    assert GatewayLlm(http, "m").complete("sys", "q") == "hi"
    body = http.calls[0][2]
    assert body["model"] == "m" and body["temperature"] == 0
    assert body["messages"][1] == {"role": "user", "content": "q"}


def test_complete_json_handles_fences():
    assert complete_json(StubLlm('```json\n{"a": 1}\n```'), "s", "p") == {"a": 1}


def test_complete_json_rejects_prose():
    with pytest.raises(ValueError):
        complete_json(StubLlm("sure thing!"), "s", "p")


def test_notifier_selection(capsys):
    assert isinstance(notifier_from(""), ConsoleNotifier)
    assert isinstance(notifier_from("https://hooks.slack.test/x"), SlackNotifier)
    ConsoleNotifier().send("hello")
    assert "hello" in capsys.readouterr().out


def test_slack_posts_text():
    n = SlackNotifier("https://hooks.slack.test/x")
    n.http = FakeHttp({"https://hooks.slack.test": None})
    n.send("report")
    assert n.http.calls[0][2] == {"text": "report"}
