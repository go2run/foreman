import unittest

from calc import CalcError, Interpreter, run


def err(src):
    try:
        run(src)
    except CalcError as e:
        return e
    raise AssertionError(f"no CalcError for {src!r}")


COUNT = "let count = fn(n) => if n == 0 then 0 else 1 + count(n - 1);"


class HiddenSyntax(unittest.TestCase):
    def test_arrow_without_spaces(self):
        self.assertEqual(run("let f = fn(x)=>x+1; f(1)"), 2)

    def test_existing_operators_still_lex(self):
        self.assertEqual(run("let a = 3; a >= 3 and a == 3 and a != 4"), True)

    def test_zero_params(self):
        self.assertEqual(run("let k = fn() => 42; k()"), 42)

    def test_call_binds_tighter_than_unary(self):
        self.assertEqual(run("let f = fn(x) => x * 2; -f(3)"), -6)
        self.assertEqual(run("let f = fn(x) => x * 2; 1 + f(3) * 2"), 13)

    def test_chained_calls(self):
        self.assertEqual(run("let add = fn(a) => fn(b) => a + b; add(1)(2)"), 3)

    def test_parenthesized_callee(self):
        self.assertEqual(run("(fn(x) => x * 2)(4)"), 8)

    def test_body_extends_right(self):
        self.assertEqual(run("let f = fn(x) => x + 1 * 2; f(1)"), 3)
        self.assertEqual(run("let f = fn(x) => if x > 0 then x else -x; f(-5)"), 5)

    def test_fn_as_argument_and_branch(self):
        self.assertEqual(run("let ap = fn(g, v) => g(v); ap(fn(z) => z * z, 7)"), 49)
        self.assertEqual(run("let pick = fn(b) => if b then fn(x) => x + 1 else fn(x) => x - 1; pick(false)(10)"), 9)

    def test_args_are_full_expressions(self):
        self.assertEqual(run("let f = fn(a, b) => a - b; f(if true then 10 else 0, 2 * 3)"), 4)

    def test_duplicate_parameter(self):
        e = err("fn(a, b, a) => a")
        self.assertIn("duplicate parameter 'a'", e.message)
        self.assertEqual((e.line, e.col), (1, 10))

    def test_fn_is_keyword(self):
        err("let fn = 1")

    def test_trailing_comma_rejected(self):
        err("fn(a,) => a")


class HiddenSemantics(unittest.TestCase):
    def test_closure_by_reference(self):
        self.assertEqual(run("let x = 1; let f = fn() => x; let x = 2; f()"), 2)

    def test_parameter_shadowing(self):
        self.assertEqual(run("let x = 100; let f = fn(x) => x + 1; f(1) + x"), 102)

    def test_lexical_not_dynamic(self):
        src = "let y = 1; let get = fn() => y; let call = fn(y) => get(); call(50)"
        self.assertEqual(run(src), 1)

    def test_counter_like_closures_independent(self):
        src = "let mk = fn(n) => fn(d) => n + d; let a = mk(10); let b = mk(20); a(1) * 100 + b(1)"
        self.assertEqual(run(src), 1121)

    def test_mutual_recursion(self):
        src = ("let even = fn(n) => if n == 0 then true else odd(n - 1);"
               "let odd = fn(n) => if n == 0 then false else even(n - 1); even(10) and odd(7)")
        self.assertEqual(run(src), True)

    def test_higher_order_compose(self):
        src = ("let compose = fn(f, g) => fn(x) => f(g(x)); let inc = fn(x) => x + 1;"
               "let dbl = fn(x) => x * 2; compose(inc, dbl)(5)")
        self.assertEqual(run(src), 11)

    def test_builtins(self):
        self.assertEqual(run("min(3, 2) + max(-1, -5) + abs(-4)"), 5)

    def test_shadow_builtin(self):
        self.assertEqual(run("let max = fn(a, b) => 0; max(3, 4)"), 0)

    def test_function_equality(self):
        self.assertEqual(run("let f = fn(x) => x; f == f"), True)
        self.assertEqual(run("let f = fn(x) => x; let g = fn(x) => x; f == g"), False)
        self.assertEqual(run("let f = fn(x) => x; f == 1"), False)
        self.assertEqual(run("let f = fn(x) => x; f != 1"), True)


class HiddenErrors(unittest.TestCase):
    def test_not_callable(self):
        e = err("let x = 5;\nx(1)")
        self.assertEqual(e.message, "not callable: number")
        self.assertEqual((e.line, e.col), (2, 2))

    def test_not_callable_bool(self):
        self.assertEqual(err("true()").message, "not callable: bool")

    def test_arity_message_and_position(self):
        e = err("let f = fn(a, b) => a; f(1, 2, 3)")
        self.assertEqual(e.message, "expected 2 arguments, got 3")
        self.assertEqual((e.line, e.col), (1, 25))

    def test_arity_singular_still_plural(self):
        self.assertEqual(err("let f = fn(a) => a; f()").message, "expected 1 arguments, got 0")

    def test_builtin_arity_and_type(self):
        self.assertEqual(err("max(1)").message, "expected 2 arguments, got 1")
        e = err("abs(true)")
        self.assertIn("type error", e.message)
        self.assertEqual((e.line, e.col), (1, 4))

    def test_function_type_errors(self):
        self.assertIn("function", err("let f = fn() => 1; f + 1").message)
        err("let f = fn() => 1; if f then 1 else 2")
        err("let f = fn() => 1; not f")

    def test_error_inside_body_position(self):
        e = err("let f = fn(a) =>\n  a / 0; f(1)")
        self.assertEqual(e.message, "division by zero")
        self.assertEqual((e.line, e.col), (2, 5))


class HiddenValuesAndRecursion(unittest.TestCase):
    def test_function_value_class(self):
        from calc.values import Function
        self.assertIsInstance(run("fn(x) => x"), Function)
        self.assertIsInstance(run("max"), Function)
        self.assertEqual(str(run("max")), "<builtin max>")
        self.assertEqual(str(run("fn() => 1")), "<fn/0>")

    def test_deep_recursion_works(self):
        self.assertEqual(run(COUNT + "count(1000)"), 1000)
        self.assertEqual(run(COUNT + "count(2500)"), 2500)

    def test_too_deep(self):
        e = err("let f = fn(n) => f(n + 1); f(1)")
        self.assertEqual(e.message, "recursion too deep")
        self.assertEqual((e.line, e.col), (1, 19))

    def test_interpreter_survives_too_deep(self):
        it = Interpreter()
        it.run(COUNT)
        with self.assertRaises(CalcError):
            it.run("count(100000)")
        self.assertEqual(it.run("count(10)"), 10)

    def test_existing_features_regression(self):
        self.assertEqual(run("-2 % 5"), 3)
        self.assertEqual(run("1 == true"), False)
        e = err("1 < 2 < 3")
        self.assertEqual((e.line, e.col), (1, 7))


if __name__ == "__main__":
    unittest.main()
