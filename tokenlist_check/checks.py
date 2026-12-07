import datetime
from typing import Any

from .keccak import eip55
from .load import show
from .model import Finding, Report
from . import rules as r


def valid_timestamp(value: str) -> bool:
    match = r.TIMESTAMP.fullmatch(value)
    if not match:
        return False
    try:
        datetime.datetime(*(int(match.group(i)) for i in range(1, 7)))
    except ValueError:
        return False
    return match.group(9) is None or (int(match.group(9)) <= 23 and int(match.group(10)) <= 59)


def check_list(doc: object) -> Report:
    report = Report()

    def add(index: str, message: str, check: str = 'schema', severity: str = 'error') -> None:
        report.findings.append(Finding(index, check, severity, message))

    if not isinstance(doc, dict):
        add('-', 'the list is not a JSON object')
        return report
    for field in r.LIST_REQUIRED:
        if field not in doc:
            add('-', 'missing required field "%s"' % field)
    if 'name' in doc:
        name = doc['name']
        if not isinstance(name, str):
            add('-', 'list name %s is not a string' % show(name))
        elif not r.LIST_NAME.fullmatch(name):
            add('-', 'list name %s is not 1 to 30 letters, digits, "_" or spaces' % show(name))
    if 'timestamp' in doc:
        value = doc['timestamp']
        if not isinstance(value, str):
            add('-', 'timestamp %s is not a string' % show(value))
        elif not valid_timestamp(value):
            add('-', 'timestamp %s is not an ISO 8601 date and time with "Z" or an offset' % show(value), 'timestamp')
    if 'version' in doc:
        version = doc['version']
        if not isinstance(version, dict):
            add('-', 'version %s is not an object' % show(version))
        else:
            for part in r.VERSION_PARTS:
                if part not in version:
                    add('-', 'version.%s is missing' % part)
                elif not r.is_int(version[part]) or version[part] < 0:
                    add('-', 'version.%s %s is not an integer of at least 0' % (part, show(version[part])))
            for key in sorted(k for k in version if k not in r.VERSION_PARTS):
                add('-', 'version has an unknown field %s' % show(key))
    tags = doc.get('tags')
    defined = tags if isinstance(tags, dict) else {}
    if 'tags' in doc:
        if not isinstance(tags, dict):
            add('-', 'list tags %s is not an object' % show(tags))
        else:
            if len(tags) > r.MAX_LIST_TAGS:
                add('-', 'list tags has %d entries, more than 20' % len(tags))
            for tag in tags:
                if not r.TAG_ID.fullmatch(tag):
                    add('-', 'tag id %s is not 1 to 10 letters, digits or "_"' % show(tag))
    if 'tokens' not in doc:
        return report
    tokens = doc['tokens']
    if not isinstance(tokens, list):
        add('-', 'tokens %s is not an array' % show(tokens))
        return report
    report.tokens = len(tokens)
    if not tokens:
        add('-', 'tokens is empty; at least 1 is required')
    if len(tokens) > r.MAX_TOKENS:
        add('-', 'tokens has %d items, more than 10000' % len(tokens))
    for i, token in enumerate(tokens):
        index = str(i)
        if not isinstance(token, dict):
            add(index, 'the token is not a JSON object')
            continue
        for field in r.TOKEN_REQUIRED:
            if field not in token:
                add(index, 'missing required field "%s"' % field)
        for key in sorted(k for k in token if k not in r.TOKEN_FIELDS):
            add(index, 'unknown field %s' % show(key))
        if 'chainId' in token and (not r.is_int(token['chainId']) or token['chainId'] < 1):
            add(index, 'chainId %s is not an integer of at least 1' % show(token['chainId']))
        address = token.get('address')
        if 'address' in token:
            if not isinstance(address, str):
                add(index, 'address %s is not a string' % show(address))
            elif not r.HEX_ADDRESS.fullmatch(address) and not r.BASE58_ADDRESS.fullmatch(address):
                add(index, 'address %s is neither 0x and 40 hex digits nor 32 to 44 base58 characters' % show(address))
        if 'decimals' in token and (not r.is_int(token['decimals']) or not 0 <= token['decimals'] <= 255):
            add(index, 'decimals %s is not an integer from 0 to 255' % show(token['decimals']))
        for field, limit in (('name', r.MAX_NAME), ('symbol', r.MAX_SYMBOL)):
            if field not in token:
                continue
            value = token[field]
            if not isinstance(value, str):
                add(index, '%s %s is not a string' % (field, show(value)))
            elif len(value) > limit:
                add(index, '%s %s has %d characters, more than %d' % (field, show(value), len(value), limit))
            elif any(r.is_space(ch) and (field == 'symbol' or ch != ' ') for ch in value):
                suffix = ' other than a space' if field == 'name' else ''
                add(index, '%s %s has a whitespace character%s' % (field, show(value), suffix))
        if 'logoURI' in token:
            value = token['logoURI']
            if not isinstance(value, str) or not r.URI.fullmatch(value):
                add(index, 'logoURI %s is not a URI with a scheme' % show(value))
        if 'tags' in token:
            value = token['tags']
            if not isinstance(value, list):
                add(index, 'tags %s is not an array' % show(value))
            else:
                if len(value) > r.MAX_TOKEN_TAGS:
                    add(index, 'tags has %d items, more than 10' % len(value))
                for tag in value:
                    if not isinstance(tag, str) or not r.TAG_ID.fullmatch(tag):
                        add(index, 'tag %s is not 1 to 10 letters, digits or "_"' % show(tag))
                    elif tag not in defined:
                        add(index, 'tag %s is not defined in the list tags' % show(tag), 'tag-undefined')
        if 'extensions' in token and not isinstance(token['extensions'], dict):
            add(index, 'extensions %s is not an object' % show(token['extensions']))
        if isinstance(address, str) and r.HEX_ADDRESS.fullmatch(address):
            body = address[2:]
            if any(ch in 'abcdefABCDEF' for ch in body):
                expected = eip55(body)
                if body != expected:
                    if body == body.lower() or body == body.upper():
                        case = 'lower' if body == body.lower() else 'upper'
                        add(index, 'address %s is all %s case, so its checksum cannot be checked; EIP-55 form is 0x%s' % (address, case, expected), 'checksum-lower', 'warning')
                    else:
                        add(index, 'address %s does not match its EIP-55 form 0x%s' % (address, expected), 'checksum')
    seen = {}
    groups = {}
    for i, token in enumerate(tokens):
        if not isinstance(token, dict):
            continue
        chain, address = token.get('chainId'), token.get('address')
        if not r.is_int(chain) or chain < 1 or not isinstance(address, str):
            continue
        if r.HEX_ADDRESS.fullmatch(address):
            key = address.lower()
        elif r.BASE58_ADDRESS.fullmatch(address):
            key = address
        else:
            continue
        pair = (chain, key)
        if pair in seen:
            add(str(i), 'chain %s address %s repeats token %d' % (chain, address, seen[pair]), 'dup-address')
        else:
            seen[pair] = i
        symbol = token.get('symbol')
        if isinstance(symbol, str) and symbol:
            group = groups.setdefault((chain, symbol), {})
            if key not in group:
                group[key] = i
    for (chain, symbol), group in groups.items():
        if len(group) >= 2:
            add('-', 'chain %s symbol %s is used by %d addresses (tokens %s)' % (chain, show(symbol), len(group), ', '.join(str(i) for i in group.values())), 'dup-symbol', 'warning')
    base58 = missing = https = ipfs = other = 0
    chains = set()
    for token in tokens:
        if not isinstance(token, dict):
            continue
        address = token.get('address')
        if isinstance(address, str) and r.BASE58_ADDRESS.fullmatch(address):
            base58 += 1
        if 'logoURI' not in token:
            missing += 1
        else:
            logo = token['logoURI']
            scheme = logo.split(':', 1)[0].lower() if isinstance(logo, str) and ':' in logo else ''
            if scheme == 'https':
                https += 1
            elif scheme == 'ipfs':
                ipfs += 1
            else:
                other += 1
        chain = token.get('chainId')
        if r.is_int(chain) and chain >= 1:
            chains.add(chain)
    if base58:
        add('-', 'base58 addresses: %d; EIP-55 does not apply to them' % base58, 'non-evm', 'info')
    add('-', 'tokens without logoURI: %d; logoURI schemes: https %d, ipfs %d, other %d' % (missing, https, ipfs, other), 'logo', 'info')
    add('-', 'distinct chainId values: %d' % len(chains), 'chains', 'info')
    return report
