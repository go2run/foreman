import unittest

from calc import CalcError, Interpreter, run


class PublicExistingFeatures(unittest.TestCase):
    def test_arithmetic(self):
        self.assertEqual(run("1 + 2 * 3"), 7)
        self.assertEqual(run("7 / 2"), 3.5)
        self.assertEqual(run("8 / 2"), 4)

    def test_let_and_if(self):
        self.assertEqual(run("let x = 4; if x > 3 then x * 10 else 0"), 40)

    def test_undefined_variable_position(self):
        with self.assertRaises(CalcError) as cm:
            run("let a = 1;\n  a + b")
        self.assertEqual((cm.exception.line, cm.exception.col), (2, 7))


class PublicFunctions(unittest.TestCase):
    def test_call_literal(self):
        self.assertEqual(run("let add = fn(a, b) => a + b; add(2, 3)"), 5)

    def test_closure(self):
        self.assertEqual(run("let make = fn(n) => fn(x) => x + n; let add5 = make(5); add5(10)"), 15)

    def test_recursion(self):
        self.assertEqual(run("let fact = fn(n) => if n <= 1 then 1 else n * fact(n - 1); fact(5)"), 120)

    def test_builtin(self):
        self.assertEqual(run("max(3, abs(-7))"), 7)

    def test_wrong_arity(self):
        with self.assertRaises(CalcError):
            run("let f = fn(a) => a; f(1, 2)")

    def test_function_str(self):
        self.assertEqual(str(run("fn(a, b) => a")), "<fn/2>")

    def test_interpreter_keeps_functions(self):
        it = Interpreter()
        it.run("let sq = fn(x) => x * x")
        self.assertEqual(it.run("sq(9)"), 81)


if __name__ == "__main__":
    unittest.main()
