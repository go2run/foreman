class CalcError(Exception):
    """Any lexing, parsing or runtime error. Carries a 1-based line and column."""

    def __init__(self, message, line, col):
        super().__init__(f"{line}:{col}: {message}")
        self.message = message
        self.line = line
        self.col = col
