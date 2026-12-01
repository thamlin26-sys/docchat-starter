"""Evaluate arithmetic after rejecting non-arithmetic characters."""
import re


def calculate(expression):
    """Return a number or an explanation for invalid arithmetic.

    >>> calculate('(7 + 5) * 3')
    36
    >>> calculate('10 / 4')
    2.5
    >>> calculate("len('abc')")
    'Invalid expression'
    >>> calculate('1 / 0')
    'Invalid arithmetic'
    >>> calculate('1 +')
    'Invalid arithmetic'
    """
    if not re.fullmatch(r'[0-9 +*/().%-]+', expression):
        return 'Invalid expression'
    try:
        return eval(expression, {'__builtins__': {}})
    except (SyntaxError, ArithmeticError):
        return 'Invalid arithmetic'
