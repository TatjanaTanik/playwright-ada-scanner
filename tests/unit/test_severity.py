# Unit tests for parse_severities: the severity words written in Gherkin steps
import pytest

from scanner.severity import parse_severities


def test_only_critical():
    assert parse_severities("critical") == ["critical"]


def test_team_names_become_axe_impacts():
    # Critical/High/Medium are the team's names for critical/serious/moderate
    assert parse_severities("Critical, High, Medium") == [
        "critical",
        "serious",
        "moderate",
    ]


def test_all_means_all_four():
    assert parse_severities("all") == ["critical", "serious", "moderate", "minor"]


def test_case_spaces_and_repeats_dont_matter():
    assert parse_severities(" SERIOUS ,high, Minor") == ["serious", "minor"]


@pytest.mark.parametrize("text", ["", "   ", " , ,"])
def test_empty_list_fails_instead_of_passing_everything(text):
    # An empty list would block nothing, so the test could never fail
    with pytest.raises(ValueError, match="No severity given"):
        parse_severities(text)


def test_unknown_word_fails_clearly():
    with pytest.raises(ValueError, match="Unknown severity 'urgent'"):
        parse_severities("critical, urgent")
