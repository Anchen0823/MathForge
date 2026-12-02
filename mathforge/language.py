"""Typed, closed input language. Render every Lean token from trusted constructors."""
import ast
import operator

ARITH = {ast.Add: ("+", operator.add), ast.Mult: ("*", operator.mul),
         ast.Sub: ("-", lambda a, b: max(0, a - b))}
REL = {ast.Eq: ("=", operator.eq), ast.LtE: ("≤", operator.le),
       ast.Lt: ("<", operator.lt), ast.NotEq: ("≠", operator.ne)}


class Formula:
    def __init__(self, expression):
        if not isinstance(expression, str) or not 0 < len(expression) <= 256:
            raise ValueError("expected 1–256 characters")
        try:
            self.node = ast.parse(expression.strip(), mode="eval").body
        except SyntaxError as exc:
            raise ValueError("invalid formula") from exc
        if sum(1 for _ in ast.walk(self.node)) > 90:
            raise ValueError("formula too large")
        self.expression = ast.unparse(self.node)
        self.render()

    @staticmethod
    def _term(node, n, render):
        if isinstance(node, ast.Name) and node.id == "n":
            return "n" if render else n
        if isinstance(node, ast.Constant) and type(node.value) is int and 0 <= node.value <= 65535:
            return f"({node.value} : Nat)" if render else node.value
        if isinstance(node, ast.BinOp) and type(node.op) in ARITH:
            sym, fn = ARITH[type(node.op)]
            a, b = (Formula._term(x, n, render) for x in (node.left, node.right))
            return f"({a} {sym} {b})" if render else fn(a, b)
        raise ValueError("expected Nat variable n, literal, +, - or *")

    @classmethod
    def _prop(cls, node, n, render):
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in REL:
            sym, fn = REL[type(node.ops[0])]
            a, b = (cls._term(x, n, render) for x in (node.left, node.comparators[0]))
            return f"({a} {sym} {b})" if render else fn(a, b)
        if isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
            parts = [cls._prop(x, n, render) for x in node.values]
            conj = isinstance(node.op, ast.And)
            if render:
                return "(" + (" ∧ " if conj else " ∨ ").join(parts) + ")"
            return all(parts) if conj else any(parts)
        raise ValueError("expected comparison, conjunction or disjunction")

    def render(self):
        return self._prop(self.node, None, True)

    @property
    def target(self):
        return "∀ n : Nat, " + self.render()

    def witness(self, bound=64):
        return next((n for n in range(bound) if not self._prop(self.node, n, False)), None)

    def children(self):
        if isinstance(self.node, ast.BoolOp) and isinstance(self.node.op, ast.And):
            return [Formula(ast.unparse(v)) for v in self.node.values]
        return []
