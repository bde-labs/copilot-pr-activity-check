import io
import json
import os
import unittest
from unittest.mock import patch

from copilot_pr_activity_check import cli

FIELDS = cli.FIELDS
CLEAN = {'total_created': 1, 'total_created_by_copilot': 0,
         'total_reviewed': 0, 'total_reviewed_by_copilot': 1,
         'total_merged': 2, 'total_merged_created_by_copilot': 0,
         'total_merged_reviewed_by_copilot': 1}
OUTPUT = ('client_telemetry_present: true\npull_requests: object\n'
          'total_created: 1\ntotal_created_by_copilot: 0\ntotal_reviewed: 0\n'
          'total_reviewed_by_copilot: 1\ntotal_merged: 2\n'
          'total_merged_created_by_copilot: 0\ntotal_merged_reviewed_by_copilot: 1\n')


class CheckTests(unittest.TestCase):
    def check(self, obj):
        return cli.check_bytes(json.dumps(obj).encode(), 'input')

    def error(self, obj, reason):
        self.assertEqual(self.check(obj), (1, '', 'input: ' + reason + '\n'))

    def raw_error(self, data, reason):
        self.assertEqual(cli.check_bytes(data, 'input'), (1, '', 'input: ' + reason + '\n'))

    def invoke(self, args):
        out, err = io.StringIO(), io.StringIO()
        with patch('sys.stdout', out), patch('sys.stderr', err):
            code = cli.main(args)
        return code, out.getvalue(), err.getvalue()

    def test_no_args_exit_2(self):
        self.assertEqual(self.invoke(['cmd']), (2, '', 'usage: copilot-pr-activity-check FILE\n'))

    def test_extra_args_exit_2(self):
        self.assertEqual(self.invoke(['cmd', 'a', 'b']), (2, '', 'usage: copilot-pr-activity-check FILE\n'))

    def test_missing_path_exit_2(self):
        self.assertEqual(self.invoke(['cmd', 'missing-file']), (2, '', 'missing-file: cannot read\n'))

    def test_directory_path_exit_2(self):
        self.assertEqual(self.invoke(['cmd', '.']), (2, '', '.: cannot read\n'))

    def test_help_argument_is_a_path(self):
        self.assertEqual(self.invoke(['cmd', '--help']), (2, '', '--help: cannot read\n'))

    def test_dev_zero_stops_at_1000001_bytes(self):
        self.assertEqual(self.invoke(['cmd', '/dev/zero']), (1, '', '/dev/zero: too large\n'))

    def test_file_over_1000000_bytes(self): self.raw_error(b' ' * 1000001, 'too large')
    def test_not_utf8(self): self.raw_error(b'\xff', 'not utf-8')
    def test_not_json(self): self.raw_error(b'{', 'not json')
    def test_bom_is_not_json(self): self.raw_error(b'\xef\xbb\xbf{}', 'not json')
    def test_leading_zero_is_not_json(self): self.raw_error(b'{"n":01}', 'not json')
    def test_nan_is_not_json(self): self.raw_error(b'{"n":NaN}', 'not json')
    def test_infinity_is_not_json(self): self.raw_error(b'{"n":Infinity}', 'not json')
    def test_negative_infinity_is_not_json(self): self.raw_error(b'{"n":-Infinity}', 'not json')
    def test_4301_digits_is_not_json(self): self.raw_error(b'{"n":' + b'9'*4301 + b'}', 'not json')
    def test_minus_4301_digits_is_not_json(self): self.raw_error(b'{"n":-' + b'9'*4301 + b'}', 'not json')
    def test_depth_101_is_not_json(self): self.raw_error(b'['*101 + b']'*101, 'not json')
    def test_depth_100_array_is_not_a_user_record(self): self.raw_error(b'['*100 + b']'*100, 'not a user record')
    def test_brackets_inside_string_do_not_add_depth(self): self.assertEqual(self.check({'x': '[{'*101})[0], 0)
    def test_duplicate_precedes_invalid_constant(self): self.raw_error(b'{"x":NaN,"x":1}', 'duplicate key')
    def test_duplicate_before_syntax_error(self):
        self.raw_error(b'{"x":1,"x":2,"z":}', 'duplicate key')
        self.raw_error(b'{"outer":{"x":1,"\\u0078":2,"z":}}', 'duplicate key')

    def test_no_duplicate_across_objects(self):
        self.assertEqual(cli.check_bytes(b'{"a":{"x":1},"b":{"x":2}}', 'input')[0], 0)

    def test_duplicate_key_top_level(self): self.raw_error(b'{"x":1,"x":2}', 'duplicate key')
    def test_duplicate_key_inside_pull_requests(self): self.raw_error(b'{"pull_requests":{"x":1,"x":2}}', 'duplicate key')
    def test_duplicate_key_in_ignored_object(self): self.raw_error(b'{"other":{"x":1,"x":2}}', 'duplicate key')
    def test_empty_object_ok(self): self.assertEqual(self.check({}), (0, 'client_telemetry_present: absent\npull_requests: absent\n', ''))
    def test_flag_false_null_ok(self): self.assertEqual(self.check({'client_telemetry_present': False, 'pull_requests': None}), (0, 'client_telemetry_present: false\npull_requests: null\n', ''))
    def test_flag_true_object_absent(self): self.error({'client_telemetry_present': True}, 'pull_requests required')
    def test_flag_true_object_null(self): self.error({'client_telemetry_present': True, 'pull_requests': None}, 'pull_requests required')
    def test_flag_false_object_forbidden(self): self.error({'client_telemetry_present': False, 'pull_requests': {}}, 'pull_requests forbidden')
    def test_flag_false_array_is_type_error(self): self.error({'client_telemetry_present': False, 'pull_requests': []}, 'pull_requests is not an object or null')
    def test_flag_false_absent_ok(self): self.assertEqual(self.check({'client_telemetry_present': False})[0], 0)
    def test_flag_null_pull_requests_null_ok(self): self.assertEqual(self.check({'client_telemetry_present': None, 'pull_requests': None})[0], 0)
    def test_flag_absent_pull_requests_null_ok(self): self.assertEqual(self.check({'pull_requests': None})[0], 0)
    def test_flag_null_pull_requests_absent_ok(self): self.assertEqual(self.check({'client_telemetry_present': None})[0], 0)
    def test_flag_absent_valid_object_ok(self): self.assertEqual(self.check({'pull_requests': CLEAN})[0], 0)
    def test_flag_null_valid_object_ok(self): self.assertEqual(self.check({'client_telemetry_present': None, 'pull_requests': CLEAN})[0], 0)
    def test_two_missing_reports_canonical_first(self): self.error({'pull_requests': {}}, 'pull_requests field missing: total_created')
    def test_missing_reported_before_extra(self): self.error({'pull_requests': {'extra': 1}}, 'pull_requests field missing: total_created')
    def test_two_extras_reports_sorted_first(self): self.error({'pull_requests': dict(CLEAN, z=0, a=0)}, 'pull_requests extra field: a')
    def test_extra_unsafe_name_rejected(self): self.error({'pull_requests': dict(CLEAN, **{'safe\n': 1})}, 'pull_requests extra field: rejected')
    def test_bool_reported_before_later_negative(self): self.error({'pull_requests': dict(CLEAN, total_created=True, total_merged=-1)}, 'pull_requests field not an integer: total_created')
    def test_negative_before_later_bool(self): self.error({'pull_requests': dict(CLEAN, total_created=-1, total_merged=True)}, 'pull_requests field negative: total_created')
    def test_negative_wins_over_later_inequality(self): self.error({'pull_requests': dict(CLEAN, total_created=-1, total_merged_created_by_copilot=5)}, 'pull_requests field negative: total_created')
    def test_reviewed_by_copilot_may_exceed_reviewed(self): self.assertEqual(self.check({'pull_requests': CLEAN})[0], 0)
    def test_merged_may_exceed_created(self): self.assertEqual(self.check({'pull_requests': CLEAN})[0], 0)
    def test_all_zeros_ok(self): self.assertEqual(self.check({'pull_requests': dict.fromkeys(FIELDS, 0)})[0], 0)
    def test_ignored_top_level_float_ok(self): self.assertEqual(self.check({'x': 1.5})[0], 0)
    def test_user_login_not_printed(self): self.assertNotIn('example-user', self.check({'user_login': 'example-user'})[1])
    def test_stdout_field_order_is_canonical(self): self.assertEqual(self.check({'client_telemetry_present': True, 'pull_requests': CLEAN})[1], OUTPUT)
    def test_whitespace_around_json_ok(self): self.assertEqual(cli.check_bytes(b' \n{} \t', 'input')[0], 0)
    def test_minus_zero_prints_zero(self): self.assertIn('total_created: 0\n', cli.check_bytes(json.dumps({'pull_requests': dict(CLEAN, total_created=0)}).replace('"total_created": 0', '"total_created": -0').encode(), 'input')[1])
    def test_huge_integer_ok(self): self.assertEqual(self.check({'pull_requests': dict(CLEAN, total_created=9999999999999999999999999999999999999999)})[0], 0)
    def test_4300_digit_count_ok(self):
        data = json.dumps({'pull_requests': CLEAN}).replace('"total_created": 1', '"total_created": ' + '9'*4300).encode()
        self.assertEqual(cli.check_bytes(data, 'input')[0], 0)
    def test_final_newline_on_success(self): self.assertTrue(self.check({})[1].endswith('\n'))
    def test_path_sanitized(self):
        for path in ('bad\npath', 'bad\rpath', '\udcff'):
            self.assertEqual(cli.check_bytes(b'!', path), (1, '', 'path: not json\n'))
    def test_samples_clean_exit_0(self): self.assertEqual(self.invoke(['cmd', 'samples/clean.json']), (0, OUTPUT, ''))
    def test_samples_telemetry_false_exit_0(self): self.assertEqual(self.invoke(['cmd', 'samples/telemetry-false.json']), (0, 'client_telemetry_present: false\npull_requests: null\n', ''))
    def test_samples_extra_field_exit_1(self): self.assertEqual(self.invoke(['cmd', 'samples/extra-field.json']), (1, '', 'samples/extra-field.json: pull_requests extra field: median_minutes_to_merge\n'))
    def test_cli_on_samples_writes_no_files(self):
        before = set(os.listdir('samples'))
        for name in ('clean.json', 'telemetry-false.json', 'extra-field.json'):
            self.invoke(['cmd', 'samples/' + name])
        self.assertEqual(set(os.listdir('samples')), before)

    def test_pyproject_restricts_package_discovery(self):
        from pathlib import Path
        pyproject = Path(__file__).resolve().parent.parent / 'pyproject.toml'
        text = pyproject.read_text(encoding='utf-8')
        self.assertIn('[tool.setuptools.packages.find]', text)
        self.assertIn('include = ["copilot_pr_activity_check*"]', text)
        try:
            from setuptools.config.pyprojecttoml import apply_configuration
            from setuptools.dist import Distribution
        except ImportError:
            return
        dist = Distribution({'name': 'copilot-pr-activity-check'})
        old_cwd = Path.cwd()
        try:
            os.chdir(pyproject.parent)
            apply_configuration(dist, pyproject)
            self.assertEqual(dist.packages, ['copilot_pr_activity_check'])
        finally:
            os.chdir(old_cwd)


def add_test(name, function):
    setattr(CheckTests, 'test_' + name, function)


def record_error(field, value, reason):
    def test(self):
        self.error({'pull_requests': dict(CLEAN, **{field: value})}, reason + field)
    return test


for field in FIELDS:
    def missing(self, name=field):
        counts = dict(CLEAN)
        del counts[name]
        self.error({'pull_requests': counts}, 'pull_requests field missing: ' + name)
    add_test('missing_' + field, missing)
    add_test('bool_' + field, record_error(field, True, 'pull_requests field not an integer: '))
    add_test('negative_' + field, record_error(field, -1, 'pull_requests field negative: '))

for label, value in [('array', []), ('null', None), ('string', 'x'), ('number', 1), ('bool', True)]:
    def top(self, obj=value): self.error(obj, 'not a user record')
    add_test('top_level_' + label, top)

for label, value in [('string', 'true'), ('number', 1), ('object', {})]:
    def flag(self, obj=value): self.error({'client_telemetry_present': obj}, 'client_telemetry_present is not a boolean or null')
    add_test('flag_' + label + '_rejected', flag)

for label, value in [('array', []), ('number', 1), ('string', 'x'), ('bool', True)]:
    def pr_type(self, obj=value): self.error({'pull_requests': obj}, 'pull_requests is not an object or null')
    add_test('pull_requests_' + label, pr_type)

for label, value in [('float', 1.0), ('string', '1'), ('null', None), ('exponent', 1e2)]:
    add_test(label + '_total_created', record_error('total_created', value, 'pull_requests field not an integer: '))

for label, extra in [('median_minutes_to_merge', 'median_minutes_to_merge'), ('total_suggestions', 'total_suggestions')]:
    def extra_test(self, name=extra): self.error({'pull_requests': dict(CLEAN, **{name: 4})}, 'pull_requests extra field: ' + name)
    add_test('extra_' + label, extra_test)

for label, child, parent in [('created_by_copilot', FIELDS[1], FIELDS[0]), ('merged_created', FIELDS[5], FIELDS[4]), ('merged_reviewed', FIELDS[6], FIELDS[4])]:
    def equal(self, c=child, p=parent): self.assertEqual(self.check({'pull_requests': dict(CLEAN, **{c: CLEAN[p]})})[0], 0)
    def exceeds(self, c=child, p=parent): self.error({'pull_requests': dict(CLEAN, **{c: CLEAN[p] + 1})}, c + ' exceeds ' + p)
    add_test(label + '_equal_ok', equal)
    add_test(label + '_exceeds', exceeds)

CheckTests.test_no_args_stdout_empty_stderr_usage = CheckTests.test_no_args_exit_2
