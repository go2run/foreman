import unittest

from jobq import CycleError, Job, Scheduler


def run(jobs, workers=1, cancels=(), limits=None):
    s = Scheduler(workers, limits)
    for j in jobs:
        s.submit(j)
    for name, at in cancels:
        s.cancel(name, at)
    return s.run()


class Public(unittest.TestCase):
    def test_serial(self):
        r = run([Job("a", 3), Job("b", 2)])
        self.assertEqual(r.finished, {"a": 3, "b": 5})
        self.assertEqual(r.makespan, 5)

    def test_parallel(self):
        r = run([Job("a", 3), Job("b", 2)], workers=2)
        self.assertEqual(r.finished, {"a": 3, "b": 2})

    def test_priority(self):
        r = run([Job("lo", 1, priority=1), Job("hi", 1, priority=5)])
        self.assertEqual([n for _, e, n in r.log if e == "start"], ["hi", "lo"])

    def test_dependency(self):
        r = run([Job("b", 1, deps=["a"]), Job("a", 2)], workers=2)
        self.assertEqual(r.finished, {"a": 2, "b": 3})

    def test_retry_then_ok(self):
        r = run([Job("a", 2, retries=2, fail_times=1, backoff=1)])
        self.assertEqual(r.status["a"], "ok")
        self.assertEqual(r.attempts["a"], 2)
        self.assertEqual(r.finished["a"], 5)  # 2 (fail) + 1 (backoff) + 2

    def test_failed_skips_dependent(self):
        r = run([Job("a", 1, fail_times=1), Job("b", 1, deps=["a"])])
        self.assertEqual(r.status, {"a": "failed", "b": "skipped"})

    def test_cycle(self):
        with self.assertRaises(CycleError) as cm:
            run([Job("a", 1, deps=["b"]), Job("b", 1, deps=["a"])])
        self.assertEqual(cm.exception.args[0], ["a", "b"])

    def test_unknown_dep(self):
        with self.assertRaises(KeyError):
            run([Job("a", 1, deps=["zzz"])])

    def test_cancel_waiting(self):
        r = run([Job("a", 5), Job("b", 1)], cancels=[("b", 2)])
        self.assertEqual(r.status, {"a": "ok", "b": "cancelled"})

    def test_new_timeout(self):
        r = run([Job("a", 5, timeout=2)])
        self.assertEqual(r.status["a"], "failed")
        self.assertEqual(r.finished["a"], 2)

    def test_new_soft_dep(self):
        r = run([Job("a", 1, fail_times=1), Job("b", 1, soft_deps=["a"])])
        self.assertEqual(r.status, {"a": "failed", "b": "ok"})


if __name__ == "__main__":
    unittest.main()
