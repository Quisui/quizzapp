import pytest

from app.scoring import feedback_message, percentage, score


@pytest.mark.parametrize(
    ("correct", "total", "expected"),
    [(2, 3, 66.67), (1, 3, 33.33), (5, 8, 62.5), (5, 5, 100.0), (0, 0, 0.0)],
)
def test_percentage(correct: int, total: int, expected: float) -> None:
    result = percentage(correct, total)

    assert isinstance(result, float)
    assert result == expected


@pytest.mark.parametrize(
    ("correct", "total", "expected"),
    [(3, 5, 0.6), (0, 5, 0.0), (5, 5, 1.0), (0, 0, 0.0)],
)
def test_score(correct: int, total: int, expected: float) -> None:
    result = score(correct, total)

    assert isinstance(result, float)
    assert result == expected


@pytest.mark.parametrize(
    ("percentage_value", "expected"),
    [
        (100, "Excellent work!"),
        (80, "Excellent work!"),
        (79.99, "Good effort, review the explanations."),
        (50, "Good effort, review the explanations."),
        (49.99, "Keep practicing, review the explanations and try again."),
        (0, "Keep practicing, review the explanations and try again."),
    ],
)
def test_feedback_message(percentage_value: float, expected: str) -> None:
    assert feedback_message(percentage_value) == expected
