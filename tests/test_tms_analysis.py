from qa_platform.agents import tms_analysis as t
from qa_platform.models import Complexity, Priority, TestCase


def case(
    i, feature="f", prio=Priority.LOW, cx=Complexity.LOW, auto=False, day="2026-05-04", who="ann"
):
    return TestCase(str(i), f"case {i}", feature, who, day, prio, cx, automated=auto)


def test_daily_digest_counts_only_the_day():
    cases = [case(1), case(2, who="bob"), case(3, day="2026-05-03")]
    d = t.daily_digest(cases, "2026-05-04")
    assert d["by_author"] == {"ann": 1, "bob": 1}
    assert d["by_priority"] == {"low": 2}


def test_over_prioritised_feature_flagged():
    cases = [case(i, prio=Priority.HIGH) for i in range(3)] + [case(i + 10) for i in range(3)]
    [h] = t.feature_hygiene(cases)
    assert h.high_share == 0.5 and h.status == "over-prioritised"
    assert len(h.unautomated_high) == 3


def test_ok_band_and_small_feature():
    ok = [case(1, prio=Priority.HIGH)] + [case(i + 10) for i in range(4)]  # 20%
    assert t.feature_hygiene(ok)[0].status == "ok"
    assert t.feature_hygiene([case(1)])[0].status == "too-small"


def test_under_prioritised():
    cases = [case(i) for i in range(10)]
    assert t.feature_hygiene(cases)[0].status == "under-prioritised"


def test_delegable_excludes_critical_automated_and_complex():
    cases = [
        case(1),
        case(2, prio=Priority.CRITICAL),
        case(3, auto=True),
        case(4, cx=Complexity.HIGH),
        case(5, prio=Priority.HIGH),
    ]
    assert [c.id for c in t.delegable_to_ai(cases)] == ["1", "5"]


def test_report_mentions_violations():
    cases = [case(i, prio=Priority.CRITICAL) for i in range(5)]
    text = t.build_report(cases, "2026-05-04").render()
    assert "over-prioritised" in text and "not automated" in text
