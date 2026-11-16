"""TextWrapper, wrap, fill, shorten. See TASK.md."""


class TextWrapper:
    def __init__(self, width=70, initial_indent="", subsequent_indent="", expand_tabs=True,
                 replace_whitespace=True, fix_sentence_endings=False, break_long_words=True,
                 drop_whitespace=True, break_on_hyphens=True, tabsize=8, *, max_lines=None,
                 placeholder=" [...]"):
        raise NotImplementedError

    def wrap(self, text):
        raise NotImplementedError

    def fill(self, text):
        raise NotImplementedError


def wrap(text, width=70, **kwargs):
    raise NotImplementedError


def fill(text, width=70, **kwargs):
    raise NotImplementedError


def shorten(text, width, **kwargs):
    raise NotImplementedError
