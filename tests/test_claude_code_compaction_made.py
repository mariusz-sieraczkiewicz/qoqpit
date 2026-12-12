"""A compaction Claude Code made ahead is no longer shown under way once its summary is made,
though the transcript names its boundary only at the next prompt."""

from datetime import UTC, datetime, timedelta

from tests.claude_code import load

SIDE_WORK = load("side_work")


def test_a_compaction_made_ahead_ends_when_its_summary_is_made() -> None:
    reader = SIDE_WORK.SideWorkReader()
    began = datetime(2026, 12, 12, 14, 53, tzinfo=UTC)
    reader.hook({"event": "PreCompact", "trigger": "auto"}, began)
    assert reader.compaction().ended is None
    reader.hook({"event": "SessionStart", "source": "compact"}, began + timedelta(minutes=1))
    assert reader.compaction() is None
