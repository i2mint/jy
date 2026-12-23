"""Utils to parse JS"""

import os
from pathlib import Path
from functools import wraps
from itertools import chain
import json

import esprima

AstScript = esprima.nodes.Script
AstNode = esprima.nodes.Node


# TODO: Parse out js docs and add them to py mirror function


class UnknownNodeType(ValueError):
    """To be raised when an AST node type wasn't handled by a function"""

    def __init__(self, node_type, context=""):
        super().__init__(f"Unknown type {context}: {node_type}")


def if_none_output_raise_unknown_type(context=""):
    def _if_none_output_raise_wrapper(func):
        @wraps(func)
        def _func(*args, **kwargs):
            output = func(*args, **kwargs)
            if output is None:
                # Note we only extract from args, if in kwargs won't work
                # For that reason, we should enforce the node to be the first,
                # positional only, argument in func
                node, *_ = args
                raise UnknownNodeType(node.type, context)
            else:
                return output

        return _func

    return _if_none_output_raise_wrapper


# def parse_js(js_code: str, encoding: str | None = None) -> AstScript:
#     if os.path.isfile(js_code):
#         js_code = Path(js_code).read_text(encoding=encoding)
#     return esprima.parse(js_code)


def parse_js(
    js_code: str,
    encoding: str | None = None,
    *,
    ingress=lambda x: x,
    egress=lambda x: x,
) -> AstScript:
    """Parse JavaScript source (or a path to a ``.js`` file) into an esprima AST.

    ``js_code`` may be a string of JS or a filesystem path, in which case the
    file is read (honoring ``encoding``). ``ingress`` preprocesses the source
    before parsing; ``egress`` post-processes the resulting AST.

    >>> tree = parse_js("const x = 42;")
    >>> tree.body[0].type
    'VariableDeclaration'
    >>> tree.body[0].declarations[0].id.name
    'x'
    """
    if os.path.isfile(js_code):
        js_code = Path(js_code).read_text(encoding=encoding)
    # Parse the code as a module
    js_code = ingress(js_code)
    return egress(esprima.parse(js_code, sourceType="module"))


parse_js_code = parse_js  # backwards compatibility alias


def extract_function_def_parts(func_def_code: str) -> str:
    """Extract the body of a function definition from its code"""
    body_tree = parse_js(func_def_code).body[0].body

    # Find the position of the first opening brace
    start = func_def_code.find("{", body_tree.start)
    # Find the position of the last closing brace
    end = func_def_code.rfind("}", body_tree.start, body_tree.end)

    return (
        func_def_code[:start],
        func_def_code[start + 1 : end],
        func_def_code[end + 1 :],
    )


def append_to_func_body(func_def_code: str, code_to_append: str) -> str:
    """Append code to the body of a function definition"""
    pre, body, post = extract_function_def_parts(func_def_code)
    return pre + "{" + body + code_to_append + "}" + post


@if_none_output_raise_unknown_type("to extract obj name from")
def _extract_obj_name(x: AstNode, /):
    if x.type == "Identifier":
        return x.name
    elif x.type == "MemberExpression":
        object_name = _extract_obj_name(x.object)
        property_name = _extract_obj_name(x.property)
        return f"{object_name}.{property_name}"


class _Undefined:
    """The default of a parameter whose default only JavaScript can compute.

    It is written ``undefined`` in a call, which makes JavaScript use its own default.
    """

    def __repr__(self):
        return "undefined"


_UNDEFINED = _Undefined()


def _literal_or_undefined(x: AstNode, /):
    is_literal = x.type == "Literal" and not x.regex
    return x.value if is_literal else _UNDEFINED


@if_none_output_raise_unknown_type("to extract params from")
def _extract_params(x: AstNode, /):
    if x.type == "Identifier":
        return dict(name=x.name)
    elif x.type == "AssignmentPattern" and x.left.type == "Identifier":
        return dict(name=x.left.name, default=_literal_or_undefined(x.right))


def extract_js_func_params(params_list):
    return map(_extract_params, params_list)


def _extract_params_from_function_expression(x):
    return extract_js_func_params(x.params)


def extract_func_name_and_params(ast_node: AstNode):
    """Extract one or several function ``(name, params)`` pair(s) from an AST node"""
    x = ast_node
    if x.type == "FunctionDeclaration":
        yield x.id.name, list(extract_js_func_params(x.params))
    elif x.type == "AssignmentExpression":
        yield (
            _extract_obj_name(x.left),
            list(extract_js_func_params(x.right.params)),
        )
    elif x.type == "VariableDeclarator":
        if x.init and x.init.params is not None:  # else it is not a function
            yield x.id.name, list(extract_js_func_params(x.init.params))
    elif x.type == "VariableDeclaration":
        # Here we may have several declarations, so we use yield from
        yield from chain.from_iterable(
            map(extract_func_name_and_params, x.declarations)
        )
    elif x.type == "ExpressionStatement":
        yield from extract_func_name_and_params(x.expression)
    elif x.type in ("ExportNamedDeclaration", "ExportDefaultDeclaration"):
        exported = x.declaration
        is_nameless = (
            exported and exported.type == "FunctionDeclaration" and not exported.id
        )
        if exported and not is_nameless:
            yield from extract_func_name_and_params(exported)


def func_name_and_params_pairs(js_code: str, *, encoding=None):
    """
    Get ``(name, params)`` pairs of function definitions extracted from ``js_code``.

    >>> js_code = '''
    ... function foo(a, b="hello", c= 3) {
    ...     return a + b.length * c
    ... }
    ... const bar = (y, z = 1) => y * z
    ... func.assigned.to.nested.prop = function (x) {
    ...     return x + 3
    ... }'''
    >>> assert list(func_name_and_params_pairs(js_code)) == [
    ...     ('foo', [
    ...         {'name': 'a'},
    ...         {'name': 'b', 'default': 'hello'},
    ...         {'name': 'c', 'default': 3}
    ...     ]),
    ...     ('bar', [
    ...         {'name': 'y'},
    ...         {'name': 'z', 'default': 1}
    ...     ]),
    ...     ('func.assigned.to.nested.prop', [
    ...         {'name': 'x'}
    ...     ])
    ... ]

    A default that is not a literal is left to JavaScript: it shows as ``undefined``.

    >>> list(func_name_and_params_pairs("export function f(a, b=[], c=a.size) {}"))
    [('f', [{'name': 'a'}, {'name': 'b', 'default': undefined}, {'name': 'c', 'default': undefined}])]

    """
    ast_script = parse_js(js_code, encoding=encoding)
    for ast_node in ast_script.body:
        # TODO: Check for type of ast_node before calling extract_func_name_and_params
        #  For now, just ignoring errors:
        try:
            yield from extract_func_name_and_params(ast_node)
        except Exception as e:
            print(f"Exception while parsing {ast_node}: {e}")


def variable_declarations_pairs(src, *, encoding=None):
    """Yield ``(name, value)`` pairs for the top-level variable declarations in JS.

    Literal, object, array and unary-minus initializers are evaluated to their
    Python equivalents; other initializer kinds yield ``None``. A leading
    ``export`` on a declaration is stripped first, so ES-module sources parse.

    >>> list(variable_declarations_pairs("const a = 3; let b = 'hi';"))
    [('a', 3), ('b', 'hi')]
    >>> list(variable_declarations_pairs("export const config = {x: 1, y: [2, 3]};"))
    [('config', {'x': 1, 'y': [2, 3]})]
    >>> list(variable_declarations_pairs("var n = -5; const flag = true;"))
    [('n', -5), ('flag', True)]
    """
    # Remove 'export ' keywords to make it valid JavaScript
    # use re to remove export that happen in the beginning of the line
    #
    #

    import re

    remove_export = lambda x: re.sub(r"^export ", "", x, flags=re.MULTILINE)

    tree = parse_js(src, encoding=encoding, ingress=remove_export)

    # Function to evaluate AST nodes into Python values
    def eval_node(node):
        if node.type == "Literal":
            return node.value
        elif node.type == "ObjectExpression":
            obj = {}
            for prop in node.properties:
                key = prop.key.name if prop.key.type == "Identifier" else prop.key.value
                value = eval_node(prop.value)
                obj[key] = value
            return obj
        elif node.type == "ArrayExpression":
            return [eval_node(elem) for elem in node.elements]
        elif node.type == "UnaryExpression":
            if node.operator == "-":
                return -eval_node(node.argument)
            else:
                return eval_node(node.argument)
        else:
            return None  # Add handling for other node types if necessary

    # Extract variables and their values

    for node in tree.body:
        if node.type == "VariableDeclaration":
            for decl in node.declarations:
                var_name = decl.id.name
                var_value = decl.init
                value = eval_node(var_value)
                yield var_name, value


def dflt_py_to_js_value_trans(x):
    """Python value -> JS literal text, via ``json.dumps`` (quotes and nesting are escaped).

    >>> dflt_py_to_js_value_trans(True), dflt_py_to_js_value_trans(None)
    ('true', 'null')
    >>> dflt_py_to_js_value_trans('say "hi"\\n')
    '"say \\\\"hi\\\\"\\\\n"'
    >>> dflt_py_to_js_value_trans([{"a": 1}, {"b": [2, "x"]}])
    '[{"a": 1}, {"b": [2, "x"]}]'

    Values ``json`` cannot encode are passed through unchanged (so a caller can
    supply a raw JS expression object whose ``str`` is the code).
    """
    try:
        return json.dumps(x)
    except (TypeError, ValueError):
        return x


import re
import uuid

_dflt_patterns_for_html_ids = (
    r'id="([^"]+)"',  # HTML id attributes
    r"#([a-zA-Z][\w\-]*)",  # CSS IDs
    r'document\.getElementById\("([^"]+)"\)',  # JS getElementById
)


def replace_ids_in_code(
    code: str, patterns: tuple[str] = _dflt_patterns_for_html_ids
) -> tuple[str, dict]:
    """
    Replaces IDs in a mixed HTML, CSS, and JS string with unique versions.

    Args:
    - code (str): The input code containing HTML, CSS, and/or JS.
    - patterns (tuple): A tuple of regex patterns to match IDs.

    Returns:
    - tuple: A tuple containing the modified code and a dictionary of old-to-new ID mappings.

    This function is useful to make id-unique copies of HTML/JS components that have IDs.
    This need was noticed and discussed in: https://github.com/i2mint/jy/discussions/3#discussioncomment-6862843

    """
    # Patterns to match IDs
    patterns = [
        r'id="([^"]+)"',  # HTML id attributes
        r"#([a-zA-Z][\w\-]*)",  # CSS IDs
        r'document\.getElementById\("([^"]+)"\)',  # JS getElementById
    ]

    replaced = {}

    # One new ID per old ID, so that the HTML, CSS and JS still refer to the same element
    def unique_id(match):
        old_id = match.group(1)
        if old_id not in replaced:
            replaced[old_id] = old_id + "_" + str(uuid.uuid4()).replace("-", "")[:8]
        before = code[match.start() : match.start(1)]
        after = code[match.end(1) : match.end()]
        return before + replaced[old_id] + after

    # Replace all IDs in the code
    for pattern in patterns:
        code = re.sub(pattern, unique_id, code)

    return code, replaced
