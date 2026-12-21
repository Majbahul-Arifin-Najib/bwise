from sqlalchemy import select

from .models import db


def next_code(prefix, column, *conditions):
    """The next 'PREFIX-001' style code. Hold a lock on the owner so two requests cannot share one."""
    codes = db.session.scalars(
        select(column).where(column.startswith(prefix, autoescape=True), *conditions)
    )
    numbers = [int(code[len(prefix):]) for code in codes if code[len(prefix):].isdigit()]
    return f"{prefix}{max(numbers, default=0) + 1:03d}"
