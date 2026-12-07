import json
from typing import Any

MAX_BYTES = 20_000_000
MAX_DIGITS = 100


class InputError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def show(value: Any) -> str:
    if isinstance(value, dict):
        return '{...}'
    if isinstance(value, list):
        return '[...]'
    if isinstance(value, str):
        return json.dumps(value[:40])
    return json.dumps(value)[:40]


def pairs(items: Any) -> dict:
    result = {}
    for key, value in items:
        if key in result:
            raise InputError('the key %s appears twice in one object' % show(key))
        result[key] = value
    return result


def constant(name: str) -> Any:
    raise InputError('%s is not valid JSON' % name)


def integer(value: str) -> int:
    if len(value.lstrip('-')) > MAX_DIGITS:
        raise InputError('an integer has more than 100 digits')
    return int(value)


def parse_bytes(data: bytes) -> object:
    if len(data) > MAX_BYTES:
        raise InputError('larger than 20000000 bytes')
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError:
        raise InputError('not UTF-8')
    if text.startswith('\ufeff'):
        raise InputError('starts with a byte order mark')
    try:
        return json.loads(text, object_pairs_hook=pairs, parse_constant=constant, parse_int=integer)
    except json.JSONDecodeError as exc:
        raise InputError('not valid JSON at line %d column %d' % (exc.lineno, exc.colno))
    except RecursionError:
        raise InputError('nested too deeply')
