"""Runtime values."""


class Function:
    arity = 0


class Closure(Function):
    def __init__(self, params, body, env):
        self.params = list(params)
        self.body = body
        self.env = env
        self.arity = len(self.params)

    def __str__(self):
        return f"<fn/{self.arity}>"

    __repr__ = __str__


class Builtin(Function):
    def __init__(self, name, arity, impl):
        self.name = name
        self.arity = arity
        self.impl = impl

    def __str__(self):
        return f"<builtin {self.name}>"

    __repr__ = __str__
