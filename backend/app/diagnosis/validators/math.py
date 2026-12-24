import ast
import re
from sympy import Rational, Symbol, expand

NUMBER = re.compile(r"[+-]?(?:[0-9]{1,9}(?:/[0-9]{1,9}|\.[0-9]{1,9})?|\.[0-9]{1,9})")


def rational(value):
    if not NUMBER.fullmatch(value) or ("/" in value and not int(value.split("/")[1])):
        raise ValueError("Enter a number or fraction with a nonzero denominator")
    return Rational(value.lstrip("+"))


def polynomial(text):
    """Bounded single-variable arithmetic, with no evaluation of input strings."""
    if len(text) > 80 or not re.fullmatch(r"[0-9x.+*/() -]+", text):
        raise ValueError("Unsupported expression")
    try:
        tree = ast.parse(text.strip(), mode="eval")
    except SyntaxError:
        raise ValueError("Invalid expression") from None
    if sum(1 for _ in ast.walk(tree)) > 40:
        raise ValueError("Expression too long")

    def visit(node):
        match node:
            case ast.Constant():
                return rational(ast.get_source_segment(text.strip(), node))
            case ast.Name(id="x"):
                return Symbol("x")
            case ast.UnaryOp(op=ast.USub(), operand=a):
                return -visit(a)
            case ast.BinOp(left=a, op=op, right=b):
                l, r = visit(a), visit(b)
                if isinstance(op, ast.Add):
                    return l + r
                if isinstance(op, ast.Sub):
                    return l - r
                if isinstance(op, ast.Mult) and not (l.free_symbols and r.free_symbols):
                    return l * r
                if isinstance(op, ast.Div) and r.is_number and r != 0:
                    return l / r
        raise ValueError("Use linear operations only")
    return expand(visit(tree.body))


def grade(question, submission):
    if submission.skipped:
        return None
    answer = submission.answer.strip()
    if question["options"]:
        if answer not in question["options"]:
            raise ValueError("Select one of the given options")
        return answer == question["expected"]
    return rational(answer) == rational(question["expected"])
