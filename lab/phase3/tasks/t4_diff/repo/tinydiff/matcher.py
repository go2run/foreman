"""SequenceMatcher and get_close_matches. See TASK.md."""


class SequenceMatcher:
    def __init__(self, isjunk=None, a="", b="", autojunk=True):
        raise NotImplementedError

    def set_seqs(self, a, b):
        raise NotImplementedError

    def set_seq1(self, a):
        raise NotImplementedError

    def set_seq2(self, b):
        raise NotImplementedError

    def find_longest_match(self, alo=0, ahi=None, blo=0, bhi=None):
        raise NotImplementedError

    def get_matching_blocks(self):
        raise NotImplementedError

    def get_opcodes(self):
        raise NotImplementedError

    def get_grouped_opcodes(self, n=3):
        raise NotImplementedError

    def ratio(self):
        raise NotImplementedError

    def quick_ratio(self):
        raise NotImplementedError

    def real_quick_ratio(self):
        raise NotImplementedError


def get_close_matches(word, possibilities, n=3, cutoff=0.6):
    raise NotImplementedError
