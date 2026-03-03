from qa_platform.models import Priority


def test_priority_is_high():
    assert Priority.CRITICAL.is_high and Priority.HIGH.is_high
    assert not Priority.MEDIUM.is_high and not Priority.LOW.is_high
