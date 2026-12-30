import datetime
import re


class Limited(ValueError):
    pass


class Missing(ValueError):
    pass


def check(test, reason):
    if not test:
        raise ValueError(reason)


def fields(value, keys):
    check(type(value) is dict and not value.keys() - set(keys), "unexpected input fields")


def token(value, optional=False):
    if value is None and optional:
        return None
    check(type(value) is str and value.strip() == value and value and
          value.casefold() not in ("unknown", "n/a", "null", "inapplicable"), "invalid metadata")
    return value


def boolean(value, optional=False):
    if value is None and optional:
        return None
    check(type(value) is bool, "expected boolean")
    return value


def integer(value, low, high, optional=False):
    if value is None and optional:
        return None
    check(type(value) is int and low <= value <= high, f"expected integer {low}..{high}")
    return value


def sequence(value, limit):
    check(type(value) is list, "expected array")
    if len(value) > limit:
        raise Limited(f"array limit {limit}")
    return value


def day(value):
    check(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", token(value)), "expected YYYY-MM-DD")
    return datetime.date.fromisoformat(value)
