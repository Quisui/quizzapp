def score(correct: int, total: int) -> float:
    return correct / total if total else 0.0


def percentage(correct: int, total: int) -> float:
    return round(correct / total * 100, 2) if total else 0.0


def feedback_message(percentage: float) -> str:
    if percentage >= 80:
        return "Excellent work!"
    if percentage >= 50:
        return "Good effort, review the explanations."
    return "Keep practicing, review the explanations and try again."
