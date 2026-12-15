import pytest

from app.scoring import percentage


@pytest.mark.parametrize(
    ("correct", "total", "expected"),
    [(2, 3, 66.67), (1, 3, 33.33), (5, 8, 62.5), (5, 5, 100.0), (0, 0, 0.0)],
)
def test_percentage(correct: int, total: int, expected: float) -> None:
    result = percentage(correct, total)

    assert isinstance(result, float)
    assert result == expected
