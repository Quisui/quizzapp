import logging
import os


class MockEmailService:
    def send(self, to: str, subject: str, body: str) -> None:
        if os.environ.get("EMAIL_FAIL") == "1":
            raise RuntimeError("Email delivery failed (EMAIL_FAIL=1)")
        logging.getLogger(__name__).info("Email to %s: %s\n%s", to, subject, body)
