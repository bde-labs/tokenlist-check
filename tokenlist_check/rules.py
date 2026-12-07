import re

LIST_REQUIRED = ('name', 'timestamp', 'version', 'tokens')
TOKEN_REQUIRED = ('chainId', 'address', 'decimals', 'name', 'symbol')
TOKEN_FIELDS = TOKEN_REQUIRED + ('logoURI', 'tags', 'extensions')
VERSION_PARTS = ('major', 'minor', 'patch')
MAX_TOKENS = 10_000
MAX_LIST_TAGS = 20
MAX_TOKEN_TAGS = 10
MAX_NAME = 60
MAX_SYMBOL = 20
LIST_NAME = re.compile(r'[A-Za-z0-9_ ]{1,30}')
TAG_ID = re.compile(r'[A-Za-z0-9_]{1,10}')
HEX_ADDRESS = re.compile(r'0x[0-9a-fA-F]{40}')
BASE58_ADDRESS = re.compile(r'[1-9A-HJ-NP-Za-km-z]{32,44}')
URI = re.compile(r'[A-Za-z][A-Za-z0-9+.-]*:[!-~]+')
TIMESTAMP = re.compile(r'([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(\.[0-9]{1,9})?(Z|[+-]([0-9]{2}):([0-9]{2}))')


def is_int(value: object) -> bool:
    return type(value) is int


def is_space(ch: str) -> bool:
    return ch.isspace() or ch == '\ufeff'
