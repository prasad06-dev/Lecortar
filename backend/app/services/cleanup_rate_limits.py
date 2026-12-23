"""Run one bounded pass of expired rate-limit window cleanup."""

from sqlalchemy.orm import Session

from app.db.session import get_engine
from app.services.abuse_controls import cleanup_rate_limit_windows


def main() -> None:
    with Session(get_engine()) as session:
        removed = cleanup_rate_limit_windows(session)
    print(f"Removed {removed} expired rate-limit windows (maximum batch: 500).")


if __name__ == "__main__":
    main()
