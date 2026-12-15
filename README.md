# Quiz App API

A Flask REST API for taking quizzes on AI development concepts. Users take a quiz, get a score with a feedback message and an explanation per question, receive their result by email, and can see their history and stats.

Stack: Python 3.12, Flask, Flask-SQLAlchemy (SQLite), Pydantic, pytest, Ruff, mypy (strict), uv.

## Install

Requires [uv](https://docs.astral.sh/uv/). uv installs Python 3.12 if it is missing.

```bash
git clone git@github.com:Quisui/quizzapp.git
cd quizzapp
uv sync
```

## Run

```bash
.venv/bin/flask --app app seed   # loads 2 AI-development quizzes, 5 questions each; safe to run twice
.venv/bin/flask --app app run    # http://127.0.0.1:5000
```

- The database is `instance/quizapp.db`. Set `SQLALCHEMY_DATABASE_URI` to use another one.
- Tables are created on startup.
- Emails are not really sent: `MockEmailService` logs them. Start the server with `EMAIL_FAIL=1` to make every send fail and see the retry path.

## Check

```bash
make check    # ruff check, ruff format --check, mypy --strict, pytest
make format   # apply ruff fixes and formatting
```

## Endpoints

All bodies are JSON. Errors always look like `{"error": "<message>"}`; invalid input also returns a `details` list from Pydantic.

| Method | Path | Purpose | Success | Errors |
|---|---|---|---|---|
| GET | `/quizzes` | List quizzes | 200 | |
| GET | `/quizzes/<id>` | View a quiz without answers | 200 | 404 |
| POST | `/quizzes` | Create a quiz | 201 | 400, 409 duplicate title |
| POST | `/users` | Create a user | 201 | 400, 409 duplicate email |
| POST | `/attempts` | Start an attempt | 201 | 400, 404 user or quiz |
| POST | `/attempts/<id>/submit` | Submit answers, get score and feedback | 200 | 400, 404, 409 already submitted |
| GET | `/attempts/<id>` | Attempt detail and notification status | 200 | 404 |
| GET | `/users/<id>/attempts` | User history | 200 | 404 |
| GET | `/users/<id>/stats` | User stats | 200 | 404 |

The examples below are real responses from a freshly seeded database. Long lists are cut to their first items.

### GET /quizzes

```bash
curl -s localhost:5000/quizzes
```

```json
[
  {"id": 1, "title": "AI model development", "description": "Training, evaluating, and improving machine learning models.", "question_count": 5},
  {"id": 2, "title": "Building LLM applications", "description": "Retrieval, prompts, evaluation, and safe application design.", "question_count": 5}
]
```

### GET /quizzes/&lt;id&gt;

Never includes `is_correct` or `explanation`.

```bash
curl -s localhost:5000/quizzes/1
```

```json
{
  "id": 1,
  "title": "AI model development",
  "description": "Training, evaluating, and improving machine learning models.",
  "questions": [
    {
      "id": 1,
      "text": "What is the purpose of a held-out test set?",
      "options": [
        {"id": 1, "text": "Increase training size"},
        {"id": 2, "text": "Estimate generalization"},
        {"id": 3, "text": "Fit model weights"},
        {"id": 4, "text": "Choose every hyperparameter"}
      ]
    }
  ]
}
```

### POST /quizzes

Each question needs at least 2 options and exactly 1 correct option. Every option needs an explanation.

```bash
curl -s -X POST localhost:5000/quizzes -H 'Content-Type: application/json' -d '{
  "title": "Prompt basics",
  "description": "Prompting 101",
  "questions": [{
    "text": "What is a system prompt?",
    "options": [
      {"text": "Instructions that set model behaviour", "is_correct": true, "explanation": "It frames every turn."},
      {"text": "The first user message", "is_correct": false, "explanation": "User messages are separate."}
    ]
  }]
}'
```

```json
{
  "id": 3,
  "title": "Prompt basics",
  "description": "Prompting 101",
  "questions": [
    {"id": 11, "text": "What is a system prompt?", "options": [
      {"id": 41, "text": "Instructions that set model behaviour"},
      {"id": 42, "text": "The first user message"}
    ]}
  ]
}
```

### POST /users

```bash
curl -s -X POST localhost:5000/users -H 'Content-Type: application/json' -d '{"name": "Ada Lovelace", "email": "ada@example.com"}'
```

```json
{"id": 1, "name": "Ada Lovelace", "email": "ada@example.com"}
```

### POST /attempts

A retake is another `POST /attempts`: it creates a new attempt and the old one stays unchanged.

```bash
curl -s -X POST localhost:5000/attempts -H 'Content-Type: application/json' -d '{"user_id": 1, "quiz_id": 1}'
```

```json
{"id": 1, "user_id": 1, "quiz_id": 1, "status": "in_progress"}
```

### POST /attempts/&lt;id&gt;/submit

One call with all answers, one option per question. Unanswered questions count as wrong, because the score is correct / total questions. The response returns 200 even if the email later fails.

```bash
curl -s -X POST localhost:5000/attempts/1/submit -H 'Content-Type: application/json' -d '{
  "answers": [
    {"question_id": 1, "option_id": 2},
    {"question_id": 2, "option_id": 5},
    {"question_id": 3, "option_id": 9}
  ]
}'
```

```json
{
  "id": 1,
  "user_id": 1,
  "quiz_id": 1,
  "status": "completed",
  "started_at": "2026-12-15T18:04:36.806800",
  "completed_at": "2026-12-15T18:04:36.809259",
  "correct": 1,
  "total": 5,
  "score": 0.2,
  "percentage": 20.0,
  "message": "Keep practicing, review the explanations and try again.",
  "notification": {"status": "pending", "retries": 0, "error": null},
  "results": [
    {"question_id": 1, "selected_option_id": 2, "correct_option_id": 2, "is_correct": true, "explanation": "Unseen data measures generalization."},
    {"question_id": 2, "selected_option_id": 5, "correct_option_id": 7, "is_correct": false, "explanation": "Training fit does not imply generalization."}
  ]
}
```

Submitting the same attempt again:

```json
{"error": "Attempt already submitted"}
```

### GET /attempts/&lt;id&gt;

Same shape as the submit response. `results` and the score fields appear only once the attempt is completed. After the email worker ran, the notification shows its final status:

```bash
curl -s localhost:5000/attempts/1
```

```json
{
  "id": 1,
  "status": "completed",
  "correct": 1,
  "total": 5,
  "percentage": 20.0,
  "notification": {"status": "sent", "retries": 0, "error": null},
  "results": ["..."]
}
```

With `EMAIL_FAIL=1` the notification ends as `{"status": "failed", "retries": 3, "error": "Email delivery failed (EMAIL_FAIL=1)"}`.

### GET /users/&lt;id&gt;/attempts

Newest first. In-progress attempts have `null` score, percentage and `completed_at`. (Attempt 2, also in progress, is left out of the example.)

```bash
curl -s localhost:5000/users/1/attempts
```

```json
[
  {"id": 4, "quiz_id": 2, "quiz_title": "Building LLM applications", "status": "in_progress",
   "started_at": "2026-12-15T18:06:02.446111", "completed_at": null, "score": null, "percentage": null},
  {"id": 3, "quiz_id": 1, "quiz_title": "AI model development", "status": "completed",
   "started_at": "2026-12-15T18:06:02.438229", "completed_at": "2026-12-15T18:06:02.442578", "score": 1.0, "percentage": 100.0},
  {"id": 1, "quiz_id": 1, "quiz_title": "AI model development", "status": "completed",
   "started_at": "2026-12-15T18:06:02.195694", "completed_at": "2026-12-15T18:06:02.199511", "score": 0.2, "percentage": 20.0}
]
```

### GET /users/&lt;id&gt;/stats

Counts completed attempts only. `average_score` is the mean percentage (here (100 + 20) / 2), `null` when there are none.

```bash
curl -s localhost:5000/users/1/stats
```

```json
{"total_attempts": 2, "average_score": 60.0}
```

## Data model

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

`is_correct` and `explanation` live only on `Option`. Whether an answer is right is read from the chosen option, never stored twice.

## Submit and email flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Route /attempts/<id>/submit
    participant S as services/attempts.py
    participant DB as SQLite
    participant X as ThreadPoolExecutor
    participant N as services/notifications.py
    participant E as Email service

    C->>R: POST answers
    R->>R: Pydantic SubmitAnswers
    R->>S: submit_attempt(id, data)
    S->>DB: UPDATE attempt SET status='completed' WHERE id=? AND status='in_progress'
    alt 0 rows updated
        S-->>C: 409 Attempt already submitted
    end
    S->>S: validate answers (400 on foreign question/option or repeat)
    S->>S: scoring.score / percentage / feedback_message
    S->>DB: answers + score + Notification(pending), one commit
    S->>X: dispatch(app, notification_id)
    S-->>C: 200 score, message, explanations
    X->>N: send_notification(app, id)
    N->>N: app.app_context()
    loop up to 3 tries, no sleep
        N->>E: send(to, subject, body)
        alt success
            N->>DB: status=sent, sent_at
        else exception
            N->>DB: retries += 1, error (status=failed after 3)
        end
    end
    Note over X,N: On startup, requeue_pending() dispatches every pending notification again
```

## Project layout

```
app/
  __init__.py        create_app: config, db, blueprints, JSON error handler, executor, email service, seed CLI, requeue
  models.py          SQLAlchemy models
  schemas.py         Pydantic input models
  scoring.py         pure functions: score, percentage, feedback_message
  email.py           MockEmailService (EMAIL_FAIL=1 makes it fail)
  seed.py            seed data and seed_quizzes()
  routes/            one thin blueprint per module: quizzes, users, attempts
  services/          all logic: quizzes, users, attempts, notifications
tests/               one test file per area, sqlite file per test, no network, no sleeps
PLAN.md              plan, acceptance criteria and every decision with its reason
```

## Design decisions

The full list with reasons is in [PLAN.md](PLAN.md#decisions). The main ones:

- **Thin routes, logic in `app/services/`, pure scoring in `app/scoring.py`.** Routes only parse input and return JSON, so services and scoring are tested directly.
- **One JSON error handler.** Services raise werkzeug errors (`NotFound`, `BadRequest`, `Conflict`); Pydantic `ValidationError` becomes 400; anything else is logged and returns 500.
- **Pydantic for every input**, including `EmailStr`, lowercased in full so `Ada@X.com` and `ada@x.com` are the same user.
- **Score is correct / total questions**, so unanswered questions count as wrong. `percentage` is rounded to 2 decimals, so 2 of 3 is 66.67 and 5 of 8 is 62.5.
- **Hidden answers.** Quiz views never return `is_correct` or `explanation`, and the seed data moves the correct option so its position gives nothing away.
- **409 on a second submit is race-safe.** The attempt is claimed with a conditional `UPDATE`; only one request can win. A rejected (400) submit rolls back, so the attempt stays open.
- **Email after commit.** The pending `Notification` is saved in the same transaction as the attempt, then a `ThreadPoolExecutor` sends it, receiving only the id and opening its own `app.app_context()`. A failed email never changes the 200.
- **Bounded retries.** At most 3 tries without sleeping; after the 3rd failure the notification is `failed` with the last error. Pending notifications are requeued on startup.
- **Injected email service.** `create_app({"EMAIL_SERVICE": ...})` replaces `MockEmailService`; tests use a recording fake. No interface class.
- **Stats count completed attempts only**; `average_score` is the mean percentage, `null` when there are none.

## Trade-offs

- **In-process thread pool instead of a queue.** No broker to run. If the process dies mid-send, the notification stays `pending` and is sent again on the next startup, so a user can get the same email twice.
- **Retries without backoff.** 3 immediate tries recover from a flaky call but not from a provider outage. It also keeps sleeps out of the tests.
- **SQLite and `create_all()` instead of migrations.** Zero setup; a schema change on an existing database needs the file deleted and re-seeded.
- **Check-then-insert for unique titles and emails.** Two identical requests at the same moment can hit the unique constraint and get a 500 instead of a 409.
- **Datetimes are stored as naive UTC**, because SQLite drops the timezone. Responses are ISO strings without an offset.
- **`DeclarativeBase` instead of `db.Model`**, because `db.Model` fails strict mypy. `Model.query` is not available; use `db.session`.

## Left out on purpose

- **Authentication.** `user_id` goes in the request body. Out of scope for this exercise; every endpoint stays testable without tokens.
- **Pagination and filtering.** Two seed quizzes and per-user history do not need it yet.
- **Editing or deleting quizzes.** Not in the acceptance criteria, and changing a quiz would alter the results of past attempts.
- **Multiple-choice questions.** Single choice matches "Option (is_correct)" and keeps scoring simple.
- **A real email provider, backoff and dead-letter handling.** The mock plus `EMAIL_FAIL=1` proves the flow; swap `EMAIL_SERVICE` for a real client.
- **Migrations (Alembic), Postgres, Docker, deployment and a frontend.** Not needed to run or test the API locally.
