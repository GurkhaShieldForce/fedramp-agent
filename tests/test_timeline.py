"""Timeline planner tests."""

from engine.timeline_planner import TimelinePlanner


def test_timeline_plan(sample_indexes):
    planner = TimelinePlanner()
    result = planner.plan(cert_class="B", team_engineers=2)
    assert result.data is not None
    assert "estimated_timeline" in result.data
    assert result.data["profile"]["class"] == "B"


def test_class_comparison(sample_indexes):
    planner = TimelinePlanner()
    result = planner.plan(cert_class="A")
    assert "class_comparison" in result.data
