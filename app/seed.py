from sqlalchemy import select

from app.models import Option, Question, Quiz, db


def seed_quizzes() -> None:
    quizzes = [
        (
            "AI model development",
            "Training, evaluating, and improving machine learning models.",
            [
                (
                    "What is the purpose of a held-out test set?",
                    [
                        (
                            "Estimate generalization",
                            "Unseen data measures generalization.",
                        ),
                        ("Fit model weights", "Training data is used to fit weights."),
                        (
                            "Choose every hyperparameter",
                            "Use validation data for tuning.",
                        ),
                        (
                            "Increase training size",
                            "Test data must stay out of training.",
                        ),
                    ],
                ),
                (
                    "What does overfitting mean?",
                    [
                        (
                            "Learning training noise",
                            "Noise can hurt unseen-data accuracy.",
                        ),
                        (
                            "Too little model capacity",
                            "Low capacity can cause underfitting.",
                        ),
                        (
                            "Perfect generalization",
                            "Training fit does not imply generalization.",
                        ),
                        (
                            "Missing all training patterns",
                            "That describes underfitting.",
                        ),
                    ],
                ),
                (
                    "Which technique can reduce overfitting?",
                    [
                        (
                            "Regularization",
                            "Regularization penalizes excessive complexity.",
                        ),
                        ("Training on test data", "This leaks evaluation information."),
                        ("Removing validation", "Validation helps detect overfitting."),
                        (
                            "Memorizing labels",
                            "Memorization does not improve generalization.",
                        ),
                    ],
                ),
                (
                    "What is a learning rate?",
                    [
                        ("Optimizer step size", "It scales each parameter update."),
                        ("Number of labels", "Label count defines the output classes."),
                        ("Test accuracy", "Accuracy is an evaluation metric."),
                        (
                            "Dataset size",
                            "Dataset size counts examples, not update size.",
                        ),
                    ],
                ),
                (
                    "What is data leakage?",
                    [
                        (
                            "Using unavailable information",
                            "This can inflate evaluation scores.",
                        ),
                        (
                            "Shuffling training rows",
                            "Shuffling alone does not leak information.",
                        ),
                        (
                            "Saving model weights",
                            "Saving weights is normal persistence.",
                        ),
                        (
                            "Reducing batch size",
                            "Batch size controls examples per update.",
                        ),
                    ],
                ),
            ],
        ),
        (
            "Building LLM applications",
            "Retrieval, prompts, evaluation, and safe application design.",
            [
                (
                    "What does retrieval-augmented generation provide?",
                    [
                        (
                            "Relevant external context",
                            "Retrieved documents inform generation.",
                        ),
                        ("Guaranteed truth", "Retrieved content can still be wrong."),
                        (
                            "Automatic weight updates",
                            "Retrieval does not train model weights.",
                        ),
                        ("Unlimited context", "Models still have context limits."),
                    ],
                ),
                (
                    "What are embeddings used for in semantic search?",
                    [
                        (
                            "Comparing meaning numerically",
                            "Similar meanings have nearby vectors.",
                        ),
                        ("Encrypting documents", "Embeddings are not encryption."),
                        (
                            "Guaranteeing exact matches",
                            "Semantic similarity is not exact equality.",
                        ),
                        (
                            "Executing prompts",
                            "Embeddings represent text rather than execute it.",
                        ),
                    ],
                ),
                (
                    "What is prompt injection?",
                    [
                        (
                            "Untrusted text redirecting behavior",
                            "It attempts to override instructions.",
                        ),
                        (
                            "A smaller batch",
                            "Batch size is unrelated to malicious instructions.",
                        ),
                        ("A model checkpoint", "A checkpoint stores model state."),
                        (
                            "A token counter",
                            "Counting tokens does not redirect behavior.",
                        ),
                    ],
                ),
                (
                    "How should an application handle generated tool arguments?",
                    [
                        (
                            "Validate before execution",
                            "Validation enforces application constraints.",
                        ),
                        (
                            "Execute any generated command",
                            "Generated commands may be unsafe.",
                        ),
                        (
                            "Trust valid JSON alone",
                            "Valid JSON can contain invalid values.",
                        ),
                        (
                            "Skip authorization",
                            "Tool actions still require authorization.",
                        ),
                    ],
                ),
                (
                    "How can you evaluate a prompt change?",
                    [
                        (
                            "Use representative evaluation cases",
                            "Shared cases expose regressions.",
                        ),
                        (
                            "Check only response length",
                            "Length alone does not measure quality.",
                        ),
                        (
                            "Inspect one easy example",
                            "One case misses varied failure modes.",
                        ),
                        (
                            "Assume newer is better",
                            "Changes require measured evidence.",
                        ),
                    ],
                ),
            ],
        ),
    ]
    for title, description, questions in quizzes:
        if db.session.scalar(select(Quiz).where(Quiz.title == title)) is not None:
            continue
        quiz = Quiz(title=title, description=description)
        for position, (text, options) in enumerate(questions, start=1):
            question = Question(text=text, position=position)
            offset = position % len(options)
            for index in range(len(options)):
                original_index = (index - offset) % len(options)
                option_text, explanation = options[original_index]
                question.options.append(
                    Option(
                        text=option_text,
                        is_correct=original_index == 0,
                        explanation=explanation,
                    )
                )
            quiz.questions.append(question)
        db.session.add(quiz)
    db.session.commit()
