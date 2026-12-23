"""Defaults that only JavaScript can compute, exported functions, and ids that match."""

import json
import re
from inspect import signature

import pytest

from jy.bridge import add_js_funcs
from jy.js_parse import func_name_and_params_pairs, replace_ids_in_code


@pytest.mark.parametrize(
    "default",
    ["-1", "{}", "[]", "[1, 2]", "a.length", "Date.now()", "`t${a}`", "() => 1", "/x/"],
)
@pytest.mark.parametrize("value_trans", [None, json.dumps])
def test_a_default_that_is_not_a_literal_is_left_to_js(default, value_trans):
    kwargs = {"value_trans": value_trans} if value_trans else {}
    js = add_js_funcs(f"function foo(a, b = {default}, c = 3) {{}}", **kwargs)
    assert str(signature(js.foo)) == "(a, b=undefined, c=3)"
    assert js.foo(1) == "foo(1, undefined, 3)"
    assert js.foo(1, c=4) == "foo(1, undefined, 4)"
    assert js.foo(1, None) == "foo(1, null, 3)"
    assert js.foo(1, [2]) == "foo(1, [2], 3)"


def test_literal_defaults_are_still_python_values():
    ((_, params),) = func_name_and_params_pairs(
        "function f(a = 1.5, b = 'x', c = true, d = null) {}"
    )
    assert [p["default"] for p in params] == [1.5, "x", True, None]


def test_exported_functions_are_found(capsys):
    js_code = """
    import {x} from './x.js';
    export function foo(a) {}
    export const bar = (b, c = 2) => b, size = 3;
    export default function baz(d) {}
    export {x};
    """
    pairs = list(func_name_and_params_pairs(js_code))
    assert pairs == [
        ("foo", [{"name": "a"}]),
        ("bar", [{"name": "b"}, {"name": "c", "default": 2}]),
        ("baz", [{"name": "d"}]),
    ]
    assert list(func_name_and_params_pairs("export default function () {}")) == []
    assert list(func_name_and_params_pairs("export default foo;")) == []
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("param", ["{x, y} = {}", "[x] = []", "{x, y}"])
def test_a_function_with_a_destructured_parameter_does_not_hide_the_others(param):
    js = add_js_funcs(f"function foo(a) {{}}\nexport function bar({param}) {{}}")
    assert list(vars(js)) == ["foo"]


def test_each_id_has_one_replacement():
    code = """
    <div id="a"></div> <div id="id"></div>
    <style>#a { color: red; } #a:hover { color: blue; } #id {}</style>
    <script>document.getElementById("a"); document.getElementById("id")</script>
    """
    new_code, replaced = replace_ids_in_code(code)
    assert set(replaced) == {"a", "id"} and len(set(replaced.values())) == 2
    a, id_ = replaced["a"], replaced["id"]
    assert re.fullmatch(r"a_\w{8}", a)
    expected = (
        code.replace('id="a"', f'id="{a}"')
        .replace('id="id"', f'id="{id_}"')
        .replace("#a", f"#{a}")
        .replace("#id", f"#{id_}")
        .replace('("a")', f'("{a}")')
        .replace('("id")', f'("{id_}")')
    )
    assert new_code == expected


def test_two_copies_get_different_ids():
    code = '<div id="a"></div>'
    assert replace_ids_in_code(code)[0] != replace_ids_in_code(code)[0]
