from sqlalchemy import select
from werkzeug.exceptions import Conflict, NotFound

from app.models import Option, Question, Quiz, db
from app.schemas import QuizCreate


def list_quizzes() -> list[dict[str, object]]:
    return [
        {
            "id": quiz.id,
            "title": quiz.title,
            "description": quiz.description,
            "question_count": len(quiz.questions),
        }
        for quiz in db.session.scalars(select(Quiz).order_by(Quiz.id))
    ]


def get_quiz(quiz_id: int) -> dict[str, object]:
    quiz = db.session.get(Quiz, quiz_id)
    if quiz is None:
        raise NotFound("Quiz not found")
    return {
        "id": quiz.id,
        "title": quiz.title,
        "description": quiz.description,
        "questions": [
            {
                "id": question.id,
                "text": question.text,
                "options": [
                    {"id": option.id, "text": option.text}
                    for option in question.options
                ],
            }
            for question in quiz.questions
        ],
    }


def create_quiz(data: QuizCreate) -> dict[str, object]:
    if db.session.scalar(select(Quiz).where(Quiz.title == data.title)) is not None:
        raise Conflict("Quiz title already exists")
    quiz = Quiz(title=data.title, description=data.description)
    for position, question_data in enumerate(data.questions, start=1):
        question = Question(text=question_data.text, position=position)
        question.options = [
            Option(**option.model_dump()) for option in question_data.options
        ]
        quiz.questions.append(question)
    db.session.add(quiz)
    db.session.commit()
    return get_quiz(quiz.id)
