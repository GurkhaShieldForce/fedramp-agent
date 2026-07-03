"""Gap analyzer tests."""

from engine.gap_analyzer import GapAnalyzer


def test_gap_analysis(sample_indexes):
    analyzer = GapAnalyzer()
    result = analyzer.analyze(["SI-02", "AC-2.2"], cert_class="B")
    assert result.data["coverage"]["total_ksi_indicators"] >= 1
    assert "gaps" in result.data


def test_parse_csv(sample_indexes):
    analyzer = GapAnalyzer()
    controls = analyzer.parse_controls_csv("AC-02\nAU-02\nSI-02")
    assert len(controls) == 3
