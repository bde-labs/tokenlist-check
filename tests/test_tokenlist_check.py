"""Tests for tokenlist_check. Every list is built in memory from invented tokens."""
import io
import json
import os
import unittest
from typing import Any, Dict, List, Tuple

from tokenlist_check.checks import check_list
from tokenlist_check.cli import FOOTER, USAGE, main, read_file
from tokenlist_check.keccak import eip55, keccak256
from tokenlist_check.load import MAX_BYTES, MAX_JSON_DEPTH, InputError, parse_bytes

# The published EIP-55 test addresses.
EIP55_CAPS = ("0x52908400098527886E0F7030069857D2E4169EE7",
              "0x8617E340B3D01FA5F11F306F4090FD50E238070D")
EIP55_LOWER = ("0xde709f2102306220921060314715629080e2fb77",
               "0x27b1fdb04752bbc536007a920d24acb045561c26")
EIP55_NORMAL = ("0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed",
                "0xfB6916095ca1df60bB79Ce92cE3Ea74c37c5d359",
                "0xdbF03B407c01E7cD3CBea99509d93f8DDDC8C6FB",
                "0xD1220A0cf47c7B9Be7A2E6BA89F429762e7b9aDb")
# Invented addresses, written in their EIP-55 form.
A1 = "0xA1A1a1a1A1A1A1A1A1a1a1a1a1a1A1A1a1A1a1a1"
B2 = "0xb2b2b2b2b2B2b2B2B2b2b2B2B2b2B2B2b2b2b2b2"
C3 = "0xc3c3c3c3c3c3c3c3c3C3C3c3C3C3C3c3C3C3c3c3"
# An invented base58 string.
BASE58 = "Tok3nL1stCheckExamp1eMintAddress111111111"
LOGO_INFO = "tokens without logoURI: 2; logoURI schemes: https 1, ipfs 1, other 1"


def token(symbol: str, address: str, chain: int = 1, **extra: Any) -> Dict[str, Any]:
    out: Dict[str, Any] = {"chainId": chain, "address": address, "decimals": 18,
                           "name": symbol + " Token", "symbol": symbol}
    out.update(extra)
    return out


def digits(n: int) -> str:
    return "0x%040d" % n


def clean_tokens() -> List[Dict[str, Any]]:
    return [
        token("T1", EIP55_NORMAL[0], logoURI="https://example.com/t1.png", tags=["stable"]),
        token("T2", EIP55_NORMAL[1], logoURI="ipfs://QmExample"),
        token("T3", EIP55_NORMAL[2], logoURI="ar://example"),
        token("T4", EIP55_NORMAL[3]),
        token("T5", A1, chain=10),
    ]


def make(tokens: Any) -> Dict[str, Any]:
    return {"name": "Example List", "timestamp": "2026-01-02T03:04:05.678Z",
            "version": {"major": 1, "minor": 0, "patch": 0},
            "tags": {"stable": {"name": "Stable", "description": "Made up"}},
            "tokens": tokens}


def found(doc: Any) -> List[Tuple[str, str, str, str]]:
    return [(f.index, f.check_id, f.severity, f.message) for f in check_list(doc).findings]


def not_info(doc: Any) -> List[Tuple[str, str, str, str]]:
    return [f for f in found(doc) if f[2] != "info"]


def schema(doc: Any) -> List[Tuple[str, str]]:
    return [(f[0], f[3]) for f in found(doc) if f[1] == "schema"]


class KeccakTests(unittest.TestCase):
    def test_keccak_vectors(self) -> None:
        self.assertEqual(keccak256(b"").hex(),
                         "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470")
        self.assertEqual(keccak256(b"abc").hex(),
                         "4e03657aea45a94fc7d47ba826c8d667c0d1e6e33a64a036ec44f58fa12d6c45")
        self.assertEqual(keccak256(b"a" * 200).hex(),
                         "96ea54061def936c4be90b518992fdc6f12f535068a256229aca54267b4d084d")

    def test_eip55_vectors(self) -> None:
        for address in EIP55_CAPS + EIP55_LOWER + EIP55_NORMAL:
            self.assertEqual("0x" + eip55(address[2:]), address)
            self.assertEqual("0x" + eip55(address[2:].lower()), address)


class ListTests(unittest.TestCase):
    def test_clean_list_only_info(self) -> None:
        self.assertEqual(found(make(clean_tokens())), [
            ("-", "logo", "info", LOGO_INFO),
            ("-", "chains", "info", "distinct chainId values: 2"),
        ])
        self.assertEqual(check_list(make(clean_tokens())).tokens, 5)

    def test_checksum_case_flip(self) -> None:
        tokens = clean_tokens()
        tokens[0]["address"] = "0x5AAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"
        self.assertEqual(not_info(make(tokens)), [
            ("0", "checksum", "error",
             "address 0x5AAeb6053F3E94C9b9A09f33669435E7Ef1BeAed does not match its EIP-55 form "
             "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"),
        ])

    def test_checksum_lower_and_upper(self) -> None:
        tokens = clean_tokens()
        tokens[1]["address"] = EIP55_NORMAL[1].lower()
        tokens[2]["address"] = "0x" + EIP55_NORMAL[2][2:].upper()
        tokens.append(token("T6", EIP55_CAPS[0]))
        tokens.append(token("T7", EIP55_LOWER[0]))
        self.assertEqual(not_info(make(tokens)), [
            ("1", "checksum-lower", "warning",
             "address 0xfb6916095ca1df60bb79ce92ce3ea74c37c5d359 is all lower case, so its checksum "
             "cannot be checked; EIP-55 form is 0xfB6916095ca1df60bB79Ce92cE3Ea74c37c5d359"),
            ("2", "checksum-lower", "warning",
             "address 0xDBF03B407C01E7CD3CBEA99509D93F8DDDC8C6FB is all upper case, so its checksum "
             "cannot be checked; EIP-55 form is 0xdbF03B407c01E7cD3CBea99509d93f8DDDC8C6FB"),
        ])

    def test_no_letter_address_no_finding(self) -> None:
        tokens = clean_tokens()
        tokens[3]["address"] = "0x" + "1234567890" * 4
        self.assertEqual(not_info(make(tokens)), [])

    def test_dup_address(self) -> None:
        tokens = clean_tokens()
        tokens.append(token("T6", A1.lower(), chain=10))
        tokens.append(token("T7", A1, chain=5))
        self.assertEqual(not_info(make(tokens)), [
            ("5", "checksum-lower", "warning",
             "address 0xa1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1 is all lower case, so its checksum "
             "cannot be checked; EIP-55 form is 0xA1A1a1a1A1A1A1A1A1a1a1a1a1a1A1A1a1A1a1a1"),
            ("5", "dup-address", "error",
             "chain 10 address 0xa1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1 repeats token 4"),
        ])

    def test_dup_symbol(self) -> None:
        tokens = clean_tokens()
        tokens.append(token("T1", B2))
        tokens.append(token("T1", EIP55_NORMAL[0]))
        tokens.append(token("T1", C3, chain=10))
        tokens.append(token("t1", C3))
        tokens.append(token("", digits(1)))
        tokens.append(token("", digits(2)))
        self.assertEqual(not_info(make(tokens)), [
            ("6", "dup-address", "error",
             "chain 1 address 0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed repeats token 0"),
            ("-", "dup-symbol", "warning",
             'chain 1 symbol "T1" is used by 2 addresses (tokens 0, 5)'),
        ])

    def test_decimals_256(self) -> None:
        tokens = clean_tokens()
        tokens[2]["decimals"] = 256
        self.assertEqual(not_info(make(tokens)), [
            ("2", "schema", "error", "decimals 256 is not an integer from 0 to 255"),
        ])

    def test_missing_symbol(self) -> None:
        tokens = clean_tokens()
        del tokens[3]["symbol"]
        self.assertEqual(not_info(make(tokens)), [
            ("3", "schema", "error", 'missing required field "symbol"'),
        ])

    def test_timestamp(self) -> None:
        doc = make(clean_tokens())
        doc["timestamp"] = "yesterday"
        self.assertEqual(not_info(doc), [
            ("-", "timestamp", "error",
             'timestamp "yesterday" is not an ISO 8601 date and time with "Z" or an offset'),
        ])
        for good in ("2026-12-01T13:05:46.954+00:00", "2026-11-30T21:42:57.579Z",
                     "2026-01-02T03:04:05-05:30", "2024-02-29T23:59:59.123456789Z"):
            doc["timestamp"] = good
            self.assertEqual(not_info(doc), [], good)
        for bad in ("2026-02-30T00:00:00Z", "2026-01-02T03:04:05z", "2026-01-02 03:04:05Z",
                    "2026-01-02T03:04:05", "2026-01-02T24:00:00Z", "2026-01-02T03:04:05+24:00",
                    "2026-01-02T03:04:05+05:60",
                    "2026-01-02T03:04:05.Z", "0000-01-02T03:04:05Z"):
            doc["timestamp"] = bad
            self.assertEqual([f[1] for f in not_info(doc)], ["timestamp"], bad)

    def test_tag_undefined(self) -> None:
        tokens = clean_tokens()
        tokens[1]["tags"] = ["stable", "gone"]
        self.assertEqual(not_info(make(tokens)), [
            ("1", "tag-undefined", "error", 'tag "gone" is not defined in the list tags'),
        ])
        doc = make(clean_tokens())
        del doc["tags"]
        self.assertEqual(not_info(doc), [
            ("0", "tag-undefined", "error", 'tag "stable" is not defined in the list tags'),
        ])

    def test_base58_non_evm(self) -> None:
        tokens = clean_tokens()
        tokens.append(token("SOLT", BASE58, chain=501000101))
        tokens.append(token("SOLU", BASE58.lower().replace("l", "L"), chain=501000101))
        self.assertEqual(found(make(tokens)), [
            ("-", "non-evm", "info", "base58 addresses: 2; EIP-55 does not apply to them"),
            ("-", "logo", "info",
             "tokens without logoURI: 4; logoURI schemes: https 1, ipfs 1, other 1"),
            ("-", "chains", "info", "distinct chainId values: 3"),
        ])

    def test_list_fields_schema(self) -> None:
        self.assertEqual(found([]), [("-", "schema", "error", "the list is not a JSON object")])
        self.assertEqual(found({}), [
            ("-", "schema", "error", 'missing required field "name"'),
            ("-", "schema", "error", 'missing required field "timestamp"'),
            ("-", "schema", "error", 'missing required field "version"'),
            ("-", "schema", "error", 'missing required field "tokens"'),
        ])
        doc = make(clean_tokens())
        doc["name"] = "Bad-Name!"
        doc["timestamp"] = 5
        doc["version"] = {"major": 1.0, "minor": -1, "patch": True, "build": 1}
        doc["tags"] = {"bad-id": {}, "ok_id": {}}
        self.assertEqual(schema(doc), [
            ("-", 'list name "Bad-Name!" is not 1 to 30 letters, digits, "_" or spaces'),
            ("-", "timestamp 5 is not a string"),
            ("-", "version.major 1.0 is not an integer of at least 0"),
            ("-", "version.minor -1 is not an integer of at least 0"),
            ("-", "version.patch true is not an integer of at least 0"),
            ("-", 'version has an unknown field "build"'),
            ("-", 'tag id "bad-id" is not 1 to 10 letters, digits or "_"'),
        ])
        doc = make(clean_tokens())
        doc["name"] = "N" * 31
        doc["version"] = {"major": 1, "minor": 0}
        doc["tags"] = {"t%d" % n: {} for n in range(21)}
        self.assertEqual(schema(doc), [
            ("-", 'list name "' + "N" * 31 + '" is not 1 to 30 letters, digits, "_" or spaces'),
            ("-", "version.patch is missing"),
            ("-", "list tags has 21 entries, more than 20"),
        ])
        doc = make(clean_tokens())
        doc["name"] = 5
        doc["version"] = "1.0.0"
        doc["tags"] = []
        self.assertEqual(schema(doc), [
            ("-", "list name 5 is not a string"),
            ("-", 'version "1.0.0" is not an object'),
            ("-", "list tags [...] is not an object"),
        ])
        self.assertEqual(found(make({})), [("-", "schema", "error", "tokens {...} is not an array")])
        self.assertEqual(found(make([])), [
            ("-", "schema", "error", "tokens is empty; at least 1 is required"),
            ("-", "logo", "info", "tokens without logoURI: 0; logoURI schemes: https 0, ipfs 0, other 0"),
            ("-", "chains", "info", "distinct chainId values: 0"),
        ])

    def test_token_count_limit(self) -> None:
        tokens = [token("S%d" % n, digits(n)) for n in range(10001)]
        tokens[10000]["decimals"] = 256
        report = check_list(make(tokens))
        self.assertEqual(report.tokens, 10001)
        self.assertEqual([(f.index, f.message) for f in report.findings if f.severity != "info"],
                         [("-", "tokens has 10001 items, more than 10000"),
                          ("10000", "decimals 256 is not an integer from 0 to 255")])
        tokens[10000]["decimals"] = 18
        self.assertEqual(not_info(make(tokens[:10000])), [])

    def test_token_field_schema(self) -> None:
        bad: List[Any] = ["nope"]
        bad.append(token("F1", digits(1), chain=0))
        bad.append(token("F2", digits(2), chain=True))
        bad.append(token("F3", "0x123"))
        bad.append(token("F4", 7))
        bad.append(token("ABCDEFGHIJKLMNOPQRSTU", digits(5)))
        bad.append(token("T 6", digits(6)))
        bad.append(dict(token("F7", digits(7)), name="N" * 61))
        bad.append(dict(token("F8", digits(8)), name="Tab\tName"))
        bad.append(token("F9", digits(9), logoURI="example.com/logo.png"))
        bad.append(token("F10", digits(10), website="https://example.com"))
        bad.append(token("F11", digits(11), tags="stable"))
        bad.append(token("F12", digits(12), tags=["stable"] * 11))
        bad.append(token("F13", digits(13), tags=["bad tag"]))
        bad.append(token("F14", digits(14), extensions=[]))
        bad.append(dict(token("F15", digits(15)), decimals=18.0))
        bad.append(token("", digits(16), name=""))
        bad.append({"name": "F17"})
        bad.append(dict(token("F18", digits(18)), name=18))
        bad.append(dict(token("F19", digits(19)), symbol=None))
        self.assertEqual(schema(make(bad)), [
            ("0", "the token is not a JSON object"),
            ("1", "chainId 0 is not an integer of at least 1"),
            ("2", "chainId true is not an integer of at least 1"),
            ("3", 'address "0x123" is neither 0x and 40 hex digits nor 32 to 44 base58 characters'),
            ("4", "address 7 is not a string"),
            ("5", 'symbol "ABCDEFGHIJKLMNOPQRSTU" has 21 characters, more than 20'),
            ("6", 'symbol "T 6" has a whitespace character'),
            ("7", 'name "' + "N" * 40 + '" has 61 characters, more than 60'),
            ("8", 'name "Tab\\tName" has a whitespace character other than a space'),
            ("9", 'logoURI "example.com/logo.png" is not a URI with a scheme'),
            ("10", 'unknown field "website"'),
            ("11", 'tags "stable" is not an array'),
            ("12", "tags has 11 items, more than 10"),
            ("13", 'tag "bad tag" is not 1 to 10 letters, digits or "_"'),
            ("14", "extensions [...] is not an object"),
            ("15", "decimals 18.0 is not an integer from 0 to 255"),
            ("17", 'missing required field "chainId"'),
            ("17", 'missing required field "address"'),
            ("17", 'missing required field "decimals"'),
            ("17", 'missing required field "symbol"'),
            ("18", "name 18 is not a string"),
            ("19", "symbol null is not a string"),
        ])

    def test_info_counts(self) -> None:
        tokens = [token("I1", digits(1), logoURI="HTTPS://example.com/a.png"),
                  token("I2", digits(2), chain=10, logoURI="ipfs://QmA"),
                  token("I3", digits(3), chain=137, logoURI="data:image/png;base64,AA=="),
                  token("I4", digits(4), chain=137, logoURI=5),
                  token("I5", digits(5), chain=0)]
        self.assertEqual([f for f in found(make(tokens)) if f[2] == "info"], [
            ("-", "logo", "info",
             "tokens without logoURI: 1; logoURI schemes: https 1, ipfs 1, other 2"),
            ("-", "chains", "info", "distinct chainId values: 3"),
        ])

    def test_order_of_findings(self) -> None:
        tokens = clean_tokens()
        tokens[0]["address"] = "0x5AAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"
        tokens[0]["decimals"] = -1
        tokens.append(token("T1", EIP55_NORMAL[0]))
        tokens.append(token("T1", B2))
        tokens.append(token("SOLT", BASE58, chain=501000101))
        doc = make(tokens)
        doc["timestamp"] = "2026-01-02"
        doc["name"] = ""
        self.assertEqual([(f[0], f[1]) for f in found(doc)], [
            ("-", "schema"), ("-", "timestamp"), ("0", "schema"), ("0", "checksum"),
            ("5", "dup-address"), ("-", "dup-symbol"), ("-", "non-evm"), ("-", "logo"),
            ("-", "chains"),
        ])


class LoadTests(unittest.TestCase):
    def test_input_errors(self) -> None:
        cases = [
            (b"x" * (MAX_BYTES + 1), "larger than 20000000 bytes"),
            (b"\xff", "not UTF-8"),
            ("\ufeff{}".encode("utf-8"), "starts with a byte order mark"),
            (b"nope", "not valid JSON at line 1 column 1"),
            (b'{\n  "a": 1,\n  "a": 2\n}', 'the key "a" appears twice in one object'),
            (b'{"a": NaN}', "NaN is not valid JSON"),
            (b"[-Infinity]", "-Infinity is not valid JSON"),
            (b"[" * 100000, "nested too deeply"),
            (b"[" * (MAX_JSON_DEPTH + 1), "nested too deeply"),
            (b"1" * 101, "an integer has more than 100 digits"),
            (b"-" + b"1" * 101, "an integer has more than 100 digits"),
        ]
        for data, message in cases:
            with self.assertRaises(InputError) as caught:
                parse_bytes(data)
            self.assertEqual(caught.exception.message, message)
        self.assertEqual(parse_bytes(b'{"a": [1, 2.5, "x", null, true]}'),
                         {"a": [1, 2.5, "x", None, True]})
        self.assertEqual(parse_bytes(b"-" + b"1" * 100), -int("1" * 100))
        note = "[" * 2000
        self.assertEqual(parse_bytes(b'{"note":"' + note.encode("ascii") + b'"}'),
                         {"note": note})


def run(argv: List[str], files: Dict[str, bytes]) -> Tuple[int, str, str]:
    def reader(path: str) -> bytes:
        if path in files:
            return files[path]
        raise InputError("cannot read the file")
    out, err = io.StringIO(), io.StringIO()
    code = main(argv, out, err, reader=reader)
    return code, out.getvalue(), err.getvalue()


def data(doc: Any) -> bytes:
    return json.dumps(doc).encode("utf-8")


class CliTests(unittest.TestCase):
    def test_text_output_and_exit_codes(self) -> None:
        self.assertEqual(FOOTER, "not checked: whether a token is real, safe or worth holding; "
                         "anything on chain; tokenMap, keywords, the list logoURI, tag names and "
                         "descriptions, and what is inside extensions; version bumps between list "
                         "versions. The schema and the list owner win.")
        code, out, err = run(["list.json"], {"list.json": data(make(clean_tokens()))})
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, "list.json - logo info: " + LOGO_INFO + "\n"
                         "list.json - chains info: distinct chainId values: 2\n"
                         "result tokens=5 errors=0 warnings=0 infos=2\n" + FOOTER + "\n")
        tokens = clean_tokens()
        tokens[1]["address"] = EIP55_NORMAL[1].lower()
        code, out, err = run(["list.json"], {"list.json": data(make(tokens))})
        self.assertEqual((code, err), (0, ""))
        self.assertIn("result tokens=5 errors=0 warnings=1 infos=2\n", out)
        tokens[2]["decimals"] = 256
        code, out, err = run(["list.json"], {"list.json": data(make(tokens))})
        self.assertEqual((code, err), (1, ""))
        self.assertTrue(out.startswith(
            "list.json 1 checksum-lower warning: address 0xfb6916095ca1df60bb79ce92ce3ea74c37c5d359"))
        self.assertIn("\nlist.json 2 schema error: decimals 256 is not an integer from 0 to 255\n", out)
        self.assertIn("\nresult tokens=5 errors=1 warnings=1 infos=2\n", out)

    def test_usage_errors(self) -> None:
        self.assertEqual(USAGE, "usage: python3 -B -m tokenlist_check [--json] LIST.json")
        good = {"a.json": data(make(clean_tokens())), "b.json": b"{}"}
        for argv, problem in (([], "give exactly one LIST.json"),
                              (["a.json", "b.json"], "give exactly one LIST.json"),
                              (["--json", "--json", "a.json"], "--json given twice"),
                              (["-x", "a.json"], "unknown option -x"),
                              (["a.json", "-"], "unknown option -"),
                              (["--json", "--help"], "unknown option --help")):
            self.assertEqual(run(argv, good), (2, "", "error: " + problem + "\n" + USAGE + "\n"), argv)

    def test_read_errors(self) -> None:
        self.assertEqual(run(["missing.json"], {}),
                         (2, "", "missing.json: input error: cannot read the file\n"))
        self.assertEqual(run(["--json", "bad.json"], {"bad.json": b"nope"}),
                         (2, "", "bad.json: input error: not valid JSON at line 1 column 1\n"))
        here = os.path.dirname(os.path.abspath(__file__))
        with self.assertRaises(InputError) as caught:
            read_file(os.path.join(here, "no-such-list.json"))
        self.assertEqual(caught.exception.message, "cannot read the file")

    def test_json_output(self) -> None:
        tokens = clean_tokens()
        tokens[2]["decimals"] = 256
        code, out, err = run(["--json", "list.json"], {"list.json": data(make(tokens))})
        self.assertEqual((code, err), (1, ""))
        obj = json.loads(out)
        self.assertEqual(list(obj), ["file", "tokens", "findings", "errors", "warnings", "infos",
                                     "not_checked"])
        self.assertEqual(obj["file"], "list.json")
        self.assertEqual(obj["tokens"], 5)
        self.assertEqual(obj["findings"][0], {"index": "2", "check": "schema", "severity": "error",
                                              "message": "decimals 256 is not an integer from 0 to 255"})
        self.assertEqual((obj["errors"], obj["warnings"], obj["infos"]), (1, 0, 2))
        self.assertEqual(obj["not_checked"], FOOTER)
        self.assertTrue(out.endswith("}\n"))


if __name__ == "__main__":
    unittest.main()
