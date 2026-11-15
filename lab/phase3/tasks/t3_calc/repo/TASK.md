# Task: add first-class functions to `calc`

`calc` is a small expression language (lexer `calc/lexer.py`, parser `calc/parser.py`,
AST `calc/ast.py`, evaluator `calc/evaluator.py`; entry points `calc.run(source)` and
`calc.Interpreter().run(source)`). Read the grammar at the top of `calc/parser.py`.
Add user-defined functions with closures, as specified below. Everything that works
today must keep working.

Public tests: `python3 -m unittest discover -s tests`. Do not edit the tests. More tests
than the public ones will be used to check your work, and they follow this
specification.

## Syntax

- **Function literal:** `fn(a, b) => body`. `fn` becomes a keyword. Zero or more
  parameter names separated by commas (no trailing comma). `body` is an expression
  that extends as far right as possible, like the branches of `if`. A function literal
  is allowed wherever `expr` is allowed (statement level, `let` values, call
  arguments, `if` branches, the body of another function, inside parentheses).
- **Call:** `callee(arg, ...)` with zero or more arguments, each a full `expr`.
  A call is a postfix operation on a primary (a name, a parenthesized expression, or
  another call), binding tighter than every other operator: `-f(2)` is `-(f(2))`,
  `f(1)(2)` calls the result of `f(1)`, `(fn(x) => x * 2)(4)` is 8.
- The token `=>` must lex as one token even without spaces (`fn(x)=>x`), and existing
  operators such as `>=` and `==` must keep working.
- A repeated parameter name raises `CalcError("duplicate parameter 'a'")` positioned at
  the second occurrence. Using `fn` as a variable name is a syntax error (`CalcError`).

## Semantics

- Functions are values. They are **lexically scoped closures**: a function captures the
  scope in which its `fn` expression was evaluated, **by reference**, so a later `let`
  in that scope is visible when the function runs. That is what makes recursion work:
  `let fact = fn(n) => if n <= 1 then 1 else n * fact(n - 1); fact(10)` is 3628800.
- A call evaluates the callee first, then the arguments left to right, then runs the
  body in a **new scope** holding the parameters, whose parent is the captured scope.
  Name lookup walks outward through parent scopes. Parameters shadow outer names.
- Builtins `abs(x)`, `min(a, b)`, `max(a, b)` exist in the global scope. They take
  numbers (anything else raises a `CalcError` type error). A `let` may shadow them.
- Calling something that is not a function raises `CalcError("not callable: number")`
  (or `bool`). Calling with the wrong number of arguments raises
  `CalcError("expected 2 arguments, got 3")` (always the word "arguments"). Both errors,
  and builtin type errors, are positioned at the call's `(` token.
- `==` and `!=` on functions compare identity (a function equals itself; two separately
  created functions are different; a function never equals a number or bool).
  Arithmetic, ordering comparisons, `not`, `and`/`or` and `if` conditions given a function
  raise a `CalcError` type error, as they do for other wrong types; the type name of a
  function in messages is `function`.
- `run()` returns function values as instances of the class `Function` from a new module
  `calc/values.py` (user functions and builtins alike). `str()` of a user function with
  N parameters is `<fn/N>`; of a builtin it is `<builtin NAME>`, for example
  `<builtin max>`.
- Recursion: call nesting up to depth 1000 must work, for example
  `let count = fn(n) => if n == 0 then 0 else 1 + count(n - 1); count(1000)` gives 1000.
  A call that would make the nesting deeper than 3000 raises
  `CalcError("recursion too deep")` positioned at that call's `(`. A Python
  `RecursionError` must never escape, and the same `Interpreter` must keep working after
  such an error.
- An `Interpreter` keeps its global scope across `run()` calls, as today.
