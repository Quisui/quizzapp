# PLAN: Quiz App REST API

## Goal

Build a Flask REST API where users take quizzes on AI development concepts, track their progress and get feedback by email.

## Decisions

| # | Question | Answer | Why |
|---|---|---|---|
| Q1 | How does a request identify the user? | No auth. `POST /users` creates a user; attempts take `user_id` in the body. | Auth is out of scope. Keeps every endpoint testable without tokens. |
| Q2 | How are answers submitted? | One batch call, one option per question. Partial answers are allowed and unanswered questions count as wrong. An option that is not part of its question returns 400. | Score = correct / total questions, so the denominator is always the full quiz. |
| D1 | Default: database | SQLite. The app uses `instance/quizapp.db`; each test uses its own file under `tmp_path`. | An in-memory SQLite DB is not shared with the email worker thread. |
| D2 | Default: schema creation | `db.create_all()` on startup. No Alembic. | Greenfield project, and "no extra abstractions". The Flask review lens asks for migrations; this is the trade-off. |
| D3 | Default: "max 3 retries" | At most 3 send attempts in total, with no sleep between them. After the 3rd failure: `status=failed`, the last error is stored and `retries=3`. | Bounded, and keeps sleeps out of tests. |
| D4 | Default: feedback message bands | ≥ 80 % "Excellent work!", ≥ 50 % "Good effort, review the explanations.", below that "Keep practicing, review the explanations and try again.". Pure function `feedback_message` in `app/scoring.py`. | The request gives no bands. |
| D5 | Default: question type | Single choice. Each question has exactly 1 correct option and ≥ 2 options, validated on create. | Simplest model that matches "Options (is_correct)". |
| D6 | Default: email service injection | `app.extensions["email_service"]` holds `MockEmailService`. With `EMAIL_FAIL=1` its `send` raises. Tests inject their own fake via `create_app(test_config)`. | One injection point and no interface class. |
| D7 | Default: waiting for the worker in tests | Tests call `app.extensions["executor"].shutdown(wait=True)` before asserting on the notification. No sleeps. | Deterministic, and the HTTP response does not need to expose the `Future`. |
| D8 | AC order | The run order is 6, 1, 2, 5, 3, 4, 7, 8. The second "5" in the request was read as a typo. | AC-5 only needs to be built once. |
| D9 | Stats | `GET /users/<id>/stats` returns `total_attempts` and `average_score`, counting completed attempts only. `average_score` is the mean of the per-attempt percentages, rounded to 2 decimals, and `null` when there are none. | An in-progress attempt has no score. |
| D10 | Percentage | `percentage(correct, total) = round(correct / total * 100, 2)`; `score` stays the 0..1 fraction. | Quizzes created through the API can have 3 questions (66.67 %), and integer rounding turned 62.5 into 62. |
| D11 | Option position | Seed data rotates the correct option's position per question; options are ordered by `Option.id`. | Hiding `is_correct` is useless if the right answer is always first. |
| D12 | Explanation per result | The chosen option's explanation; for an unanswered question, the correct option's. Shown only after submit. | Every option carries its own explanation, so a wrong pick explains why it is wrong. |
| D13 | Double submit | A conditional `UPDATE attempt SET status='completed' WHERE id=? AND status='in_progress'`; 0 rows updated means 409. A rejected (400) submit rolls back, so the attempt can still be submitted. | A status check alone lets two concurrent submits both succeed. |
| D14 | Notification per attempt | 0..1, created at submit. An in-progress attempt has none. | The email needs the score and `completed_at`; a notification created earlier would be requeued before the attempt is finished. |
| D15 | Models base | Models subclass a `DeclarativeBase` passed as `SQLAlchemy(model_class=Base)`, not `db.Model`. | `db.Model` fails strict mypy (`Class cannot subclass "Model" (has type "Any")`). |
| D16 | Email validation | Pydantic `EmailStr` (`email-validator`), lowercased in full; duplicate email returns 409. Duplicates rely on the unique constraint mapped to 409 in the error handler. | `EmailStr` only lowercases the domain. |

## ER diagram

```mermaid
erDiagram
    USER ||--o{ ATTEMPT : takes
    QUIZ ||--o{ QUESTION : has
    QUESTION ||--o{ OPTION : has
    QUIZ ||--o{ ATTEMPT : "taken in"
    ATTEMPT ||--o{ ANSWER : records
    QUESTION ||--o{ ANSWER : "answered by"
    OPTION ||--o{ ANSWER : "chosen in"
    ATTEMPT ||--o| NOTIFICATION : triggers

    USER {
        int id PK
        string name
        string email UK
        datetime created_at
    }
    QUIZ {
        int id PK
        string title UK
        string description
        datetime created_at
    }
    QUESTION {
        int id PK
        int quiz_id FK
        string text
        int position
    }
    OPTION {
        int id PK
        int question_id FK
        string text
        bool is_correct
        string explanation
    }
    ATTEMPT {
        int id PK
        int user_id FK
        int quiz_id FK
        string status "in_progress | completed"
        int correct_count
        int total_questions
        float score "correct / total, 0..1"
        datetime started_at
        datetime completed_at
    }
    ANSWER {
        int id PK
        int attempt_id FK
        int question_id FK
        int option_id FK
    }
    NOTIFICATION {
        int id PK
        int attempt_id FK, UK
        string status "pending | sent | failed"
        int retries
        string error
        datetime sent_at
    }
```

## Acceptance criteria

Run order: AC-6, AC-1, AC-2, AC-5, AC-3, AC-4, AC-7, AC-8. For each AC: show the test failing first, then passing, then pause for user review.

- **AC-6:** `flask seed` loads 2 AI-development quizzes with 5 questions each. Running it twice does not duplicate them.
- **AC-1:** `GET /quizzes` lists quizzes, `GET /quizzes/<id>` shows one, `POST /quizzes` creates one with questions and options. Quiz views never include `is_correct` or `explanation`.
- **AC-2:** `POST /users` creates a user. `POST /attempts {user_id, quiz_id}` starts an attempt. `POST /attempts/<id>/submit {answers:[{question_id, option_id}]}` returns score = correct / total questions, correct/total counts, a per-question explanation and a message based on the percentage.
- **AC-5:** submitting an already completed attempt returns 409.
- **AC-3:**
  - Submit returns 200 even when the email fails.
  - The email includes the user's name and email, the quiz title, correct/total and `completed_at`.
  - The pending Notification is saved in the same transaction as the completed attempt.
  - After commit, the notification is sent on a `ThreadPoolExecutor`. Only the id is passed, inside `app.app_context()`, with at most 3 tries.
  - Pending notifications are requeued on startup.
  - `GET /attempts/<id>` shows the notification status, and shows results only when the attempt is completed.
- **AC-4:** a retake creates a new attempt. The old attempt and its answers stay unchanged.
- **AC-7:** `GET /users/<id>/attempts` returns the user's history. `GET /users/<id>/stats` returns `total_attempts` and `average_score`.
- **AC-8:** unit tests cover `score`, the message bands, email success (`sent`) and email failure (`failed`, `retries=3`, error stored).

## Approach

| File | Purpose |
|---|---|
| `app/__init__.py` | `create_app(test_config=None)`: config, db, blueprints, JSON error handler, executor, email service, `seed` CLI, requeue of pending notifications. |
| `app/models.py` | `db` plus the 7 models above. |
| `app/schemas.py` | Pydantic input models: `QuizCreate`, `UserCreate`, `AttemptCreate`, `SubmitAnswers`. |
| `app/scoring.py` | Pure functions `score(correct, total)` and `feedback_message(percentage)`. |
| `app/email.py` | `MockEmailService.send(to, subject, body)`; raises when `EMAIL_FAIL=1`. |
| `app/seed.py` | Seed data and `seed_quizzes()` (idempotent). |
| `app/services/quizzes.py` | List, get and create quizzes; public serialization without answer data. |
| `app/services/users.py` | Create user, history, stats. |
| `app/services/attempts.py` | Start, submit (409 if already completed), detail. |
| `app/services/notifications.py` | `dispatch(app, notification_id)`, `send_notification(app, notification_id)` with the retry loop, `requeue_pending(app)`. |
| `app/routes/quizzes.py`, `users.py`, `attempts.py` | One thin blueprint per module. |
| `tests/conftest.py` | `app` fixture (tmp sqlite file, fake email service), `client`. |
| `tests/test_<ac>.py` | One test file per AC. |

## Out of scope

Auth, pagination, migrations, a real email provider, frontend, deployment.

## Done check

`make check` is green: ruff, ruff format, strict mypy and pytest. Each AC has a test that was shown failing before it passed.

## Process

- Codex implements each AC from a short brief, using `.venv/bin/*` (no `uv`).
- Claude reviews each diff, runs `make check` and pauses for the user's review.
- A fresh, read-only Claude subagent runs the final audit, with the Flask review lens merged in. Codex does not audit.
- One branch and pull request per AC (AC-6, AC-1, AC-2 and AC-5 shipped together in PR #1). Merging into `master` needs the user's permission each time.
- The ER diagram above matches `app/models.py`. The README has the submit and email sequence diagram.
