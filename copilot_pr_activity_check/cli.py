"""Validate a saved per-user pull request activity record."""

import json
import re
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

FIELDS = (
    "total_created", "total_created_by_copilot", "total_reviewed",
    "total_reviewed_by_copilot", "total_merged",
    "total_merged_created_by_copilot", "total_merged_reviewed_by_copilot",
)
SUBSETS = ((FIELDS[1], FIELDS[0]), (FIELDS[5], FIELDS[4]), (FIELDS[6], FIELDS[4]))
ABSENT = object()


class DuplicateKey(Exception):
    pass


def _pairs(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKey
        result[key] = value
    return result


def _integer(token: str) -> int:
    if len(token.lstrip('-')) > 4300:
        raise ValueError('integer too long')
    return int(token)


def _too_deep(text: str) -> bool:
    depth = 0
    string = False
    escaped = False
    for char in text:
        if string:
            if escaped:
                escaped = False
            elif char == '\\':
                escaped = True
            elif char == '"':
                string = False
        elif char == '"':
            string = True
        elif char in '[{':
            depth += 1
            if depth > 100:
                return True
        elif char in ']}':
            depth -= 1
    return False



def _duplicate_key(text: str) -> bool:
    """Find keys in object prefixes, including objects with incomplete values."""
    # Each frame is [container type, expected token, keys already seen].
    stack: List[List[Any]] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char in ' \t\r\n':
            index += 1
            continue
        if char == '"':
            try:
                value, end = json.decoder.scanstring(text, index + 1, True)
            except (ValueError, RecursionError):
                return False
            if stack and stack[-1][0] == '{' and stack[-1][1] == 'key':
                after = end
                while after < len(text) and text[after] in ' \t\r\n':
                    after += 1
                if after >= len(text) or text[after] != ':':
                    return False
                keys = stack[-1][2]
                if value in keys:
                    return True
                keys.add(value)
                stack[-1][1] = 'colon'
            elif stack and stack[-1][1] == 'value':
                stack[-1][1] = 'end'
            else:
                return False
            index = end
            continue
        if char in '{[':
            if stack:
                if stack[-1][1] != 'value':
                    return False
                stack[-1][1] = 'end'
            stack.append([char, 'key' if char == '{' else 'value', set()])
        elif char in '}]':
            if not stack or stack[-1][0] != ('{' if char == '}' else '['):
                return False
            stack.pop()
        elif char == ':':
            if not stack or stack[-1][1] != 'colon':
                return False
            stack[-1][1] = 'value'
        elif char == ',':
            if not stack or stack[-1][1] != 'end':
                return False
            stack[-1][1] = 'key' if stack[-1][0] == '{' else 'value'
        else:
            if stack and stack[-1][1] != 'value':
                return False
            if stack:
                stack[-1][1] = 'end'
            while index < len(text) and text[index] not in ' \t\r\n,]}':
                index += 1
            continue
        index += 1
    return False


def _path_text(path: str) -> str:
    try:
        path.encode('utf-8')
    except UnicodeEncodeError:
        return 'path'
    return 'path' if '\n' in path or '\r' in path else path


def check_bytes(data: bytes, path: str) -> Tuple[int, str, str]:
    """Return (exit code, stdout, stderr) for a saved record."""
    def fail(reason: str) -> Tuple[int, str, str]:
        return 1, '', '{}: {}\n'.format(_path_text(path), reason)

    if len(data) > 1000000:
        return fail('too large')
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError:
        return fail('not utf-8')
    if _too_deep(text):
        return fail('not json')
    if _duplicate_key(text):
        return fail('duplicate key')
    invalid_token: List[bool] = []

    def parse_integer(token: str) -> int:
        try:
            return _integer(token)
        except ValueError:
            invalid_token.append(True)
            return 0

    def parse_constant(token: str) -> None:
        invalid_token.append(True)
        return None

    try:
        record = json.loads(text, object_pairs_hook=_pairs, parse_int=parse_integer,
                            parse_constant=parse_constant)
    except DuplicateKey:
        return fail('duplicate key')
    except (ValueError, RecursionError):
        return fail('not json')
    if invalid_token:
        return fail('not json')
    if not isinstance(record, dict):
        return fail('not a user record')
    flag = record.get('client_telemetry_present', ABSENT)
    if flag is not ABSENT and flag is not None and flag is not True and flag is not False:
        return fail('client_telemetry_present is not a boolean or null')
    prs = record.get('pull_requests', ABSENT)
    if prs is not ABSENT and prs is not None and not isinstance(prs, dict):
        return fail('pull_requests is not an object or null')
    if flag is True and (prs is ABSENT or prs is None):
        return fail('pull_requests required')
    if flag is False and isinstance(prs, dict):
        return fail('pull_requests forbidden')
    if isinstance(prs, dict):
        for name in FIELDS:
            if name not in prs:
                return fail('pull_requests field missing: ' + name)
        extras = sorted(set(prs) - set(FIELDS))
        if extras:
            name = extras[0]
            if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name):
                name = 'rejected'
            return fail('pull_requests extra field: ' + name)
        for name in FIELDS:
            value = prs[name]
            if not isinstance(value, int) or isinstance(value, bool):
                return fail('pull_requests field not an integer: ' + name)
            if value < 0:
                return fail('pull_requests field negative: ' + name)
        for child, parent in SUBSETS:
            if prs[child] > prs[parent]:
                return fail('{} exceeds {}'.format(child, parent))
    flag_text = 'absent' if flag is ABSENT else 'null' if flag is None else 'true' if flag is True else 'false'
    state = 'absent' if prs is ABSENT else 'null' if prs is None else 'object'
    lines = ['client_telemetry_present: ' + flag_text, 'pull_requests: ' + state]
    if isinstance(prs, dict):
        lines.extend('{}: {}'.format(name, prs[name]) for name in FIELDS)
    return 0, '\n'.join(lines) + '\n', ''


def main(argv: Optional[Sequence[str]] = None) -> int:
    if argv is None:
        argv = sys.argv
    if len(argv) != 2:
        sys.stderr.write('usage: copilot-pr-activity-check FILE\n')
        return 2
    path = argv[1]
    try:
        with open(path, 'rb') as stream:
            data = stream.read(1000001)
    except (OSError, ValueError):
        sys.stderr.write('{}: cannot read\n'.format(_path_text(path)))
        return 2
    code, stdout, stderr = check_bytes(data, path)
    sys.stdout.write(stdout)
    sys.stderr.write(stderr)
    return code
