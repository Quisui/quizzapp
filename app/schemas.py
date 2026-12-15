from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    EmailStr,
    Field,
    StringConstraints,
    model_validator,
)

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class OptionCreate(BaseModel):
    text: NonEmptyString
    is_correct: bool
    explanation: NonEmptyString


class QuestionCreate(BaseModel):
    text: NonEmptyString
    options: list[OptionCreate] = Field(min_length=2)

    @model_validator(mode="after")
    def validate_correct_option(self) -> Self:
        if sum(option.is_correct for option in self.options) != 1:
            raise ValueError("Exactly one option must be correct")
        return self


class QuizCreate(BaseModel):
    title: NonEmptyString
    description: NonEmptyString
    questions: list[QuestionCreate] = Field(min_length=1)


class UserCreate(BaseModel):
    name: NonEmptyString
    email: Annotated[EmailStr, AfterValidator(str.lower)]


class AttemptCreate(BaseModel):
    user_id: int
    quiz_id: int


class AnswerIn(BaseModel):
    question_id: int
    option_id: int


class SubmitAnswers(BaseModel):
    answers: list[AnswerIn]
