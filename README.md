# tokenlist-check

Catch schema errors, bad EIP-55 checksums, duplicate tokens and undefined tags in a saved Uniswap-format token list.

[![Checks](https://github.com/bde-labs/tokenlist-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/tokenlist-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/tokenlist-check tokenlist-check LIST.json

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/tokenlist-check
tokenlist-check LIST.json

# Or clone the repository and run the module on the bundled synthetic samples
git clone https://github.com/bde-labs/tokenlist-check.git && cd tokenlist-check
python3 -B -m tokenlist_check samples/list.json
python3 -B -m tokenlist_check samples/bad_list.json
bash check
```

Output of `python3 -B -m tokenlist_check samples/bad_list.json` (exit code 1):

```text
samples/bad_list.json 0 checksum error: address 0x5AAeb6053F3E94C9b9A09f33669435E7Ef1BeAed does not match its EIP-55 form 0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed
samples/bad_list.json 1 tag-undefined error: tag "unknown" is not defined in the list tags
samples/bad_list.json 3 schema error: decimals 256 is not an integer from 0 to 255
samples/bad_list.json - dup-symbol warning: chain 1 symbol "T2" is used by 2 addresses (tokens 1, 2)
samples/bad_list.json - logo info: tokens without logoURI: 4; logoURI schemes: https 0, ipfs 0, other 0
samples/bad_list.json - chains info: distinct chainId values: 1
result tokens=4 errors=3 warnings=1 infos=2
not checked: whether a token is real, safe or worth holding; anything on chain; tokenMap, keywords, the list logoURI, tag names and descriptions, and what is inside extensions; version bumps between list versions. The schema and the list owner win.
```

An offline checker for a saved token list in the Uniswap token-list JSON
format: the file that wallets and swap screens load to know which tokens exist.

Engineering demo. It checks the list file, not the tokens. It does not say
that a token is real, safe or worth holding, and it never ranks tokens. The
published schema and the list owner win.

## Run

    python3 -B -m tokenlist_check [--json] LIST.json

The tool only reads the file you give it. It never opens a network connection,
never looks a token up and never writes a file.

Output: one line per finding, `<file> <token-index> <check-id> <severity>: <message>`
(`<token-index>` counts from 0; `-` when a finding is about the whole list),
then a `result` line and a `not checked:` line. `--json` prints the same as
one JSON object.

Exit codes: 0 no error finding, 1 at least one error, 2 a usage error or a
file that cannot be read (larger than 20,000,000 bytes, not UTF-8, a byte
order mark, not valid JSON, a key repeated in one object, the words `NaN`
or `Infinity`, nesting too deep, or an integer with more than 100 digits).

## Checks

- `schema`: the limits of the published `tokenlist.schema.json`, restated:
  required fields, list name, `version` parts, 1 to 10,000 tokens, token
  `chainId`, `address`, `decimals` (0 to 255), `name` (up to 60 characters),
  `symbol` (up to 20, no whitespace), `logoURI`, `tags` (up to 10) and
  `extensions` types, and unknown token fields. A number such as `1.0` is not
  an integer here. Whitespace means Python's `str.isspace()` or U+FEFF, a
  little wider than the schema's pattern.
- `checksum`: an `0x` address in mixed case that does not match its EIP-55
  casing. That is a typing slip or a wrong address.
- `checksum-lower`: an `0x` address in all lower or all upper case whose
  EIP-55 form has both. The schema allows it, but its checksum cannot be
  checked.
- `non-evm`: the count of base58 addresses. EIP-55 does not apply to them.
- `dup-address`: the same `chainId` and address twice (`0x` addresses
  compared in lower case, base58 addresses exactly).
- `dup-symbol`: one `chainId` and symbol used by more than one address.
  Symbols are compared exactly.
- `timestamp`: the list timestamp must be an ISO 8601 date and time with `Z`
  or an offset.
- `tag-undefined`: a token tag that is not in the list's `tags` map.
- `logo`, `chains`: counts of tokens without `logoURI`, of `logoURI` schemes
  and of distinct `chainId` values.

Keccak-256 is written in this project. Python's `hashlib.sha3_256` is a
different hash and must not be used for EIP-55.

## Test

    bash check

The tests build tiny made-up lists in memory with invented addresses and the
published EIP-55 test addresses. No real token list or token address is
included.

## Contributing

Bug reports and ideas are welcome. Open an issue at https://github.com/bde-labs/tokenlist-check/issues or start a thread at https://github.com/bde-labs/tokenlist-check/discussions. Run `bash check` before you send a pull request.
