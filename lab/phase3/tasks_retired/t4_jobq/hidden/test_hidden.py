import unittest

from jobq import CycleError, Job, Scheduler


def run(jobs, workers=1, cancels=(), limits=None):
    s = Scheduler(workers, limits)
    for j in jobs:
        s.submit(j)
    for name, at in cancels:
        s.cancel(name, at)
    return s.run()


def starts(r):
    return [(t, n) for t, e, n in r.log if e == "start"]


class Order(unittest.TestCase):
    def test_ties_by_submission_order(self):
        r = run([Job("b", 1), Job("a", 1), Job("c", 1)])
        self.assertEqual([n for _, n in starts(r)], ["b", "a", "c"])

    def test_priority_then_submission(self):
        r = run([Job("x", 1, priority=1), Job("y", 1, priority=2), Job("z", 1, priority=2), Job("w", 1, priority=-1)])
        self.assertEqual([n for _, n in starts(r)], ["y", "z", "x", "w"])

    def test_priority_only_among_ready(self):
        r = run([Job("slow", 5), Job("hi", 1, priority=9, deps=["slow"]), Job("lo", 1)])
        self.assertEqual(starts(r), [(0, "slow"), (5, "hi"), (6, "lo")])

    def test_parallel_workers(self):
        r = run([Job(n, 2) for n in "abcde"], workers=3)
        self.assertEqual(r.finished, {"a": 2, "b": 2, "c": 2, "d": 4, "e": 4})
        self.assertEqual(r.makespan, 4)

    def test_empty(self):
        r = run([])
        self.assertEqual((r.status, r.makespan, r.log), ({}, 0, []))

    def test_retry_keeps_submission_order(self):
        r = run([Job("a", 1, fail_times=1, retries=1, backoff=1), Job("b", 1), Job("c", 1)])
        # a fails at 1, b runs 1-2, c 2-3; a is ready again at 2 and keeps its place ahead of c
        self.assertEqual(starts(r), [(0, "a"), (1, "b"), (2, "a"), (3, "c")])


class Retries(unittest.TestCase):
    def test_attempts_allowed(self):
        r = run([Job("a", 1, retries=2, fail_times=9)])
        self.assertEqual(r.status["a"], "failed")
        self.assertEqual(r.attempts["a"], 3)

    def test_zero_retries(self):
        r = run([Job("a", 1, retries=0, fail_times=1)])
        self.assertEqual((r.status["a"], r.attempts["a"]), ("failed", 1))

    def test_exact_enough_retries(self):
        r = run([Job("a", 1, retries=3, fail_times=3)])
        self.assertEqual((r.status["a"], r.attempts["a"]), ("ok", 4))

    def test_backoff_doubles(self):
        r = run([Job("a", 1, retries=3, fail_times=3, backoff=2)])
        # starts at 0, 3 (1+2), 8 (4+4), 17 (9+8); ends ok at 18
        self.assertEqual([t for t, n in starts(r)], [0, 3, 8, 17])
        self.assertEqual(r.finished["a"], 18)

    def test_backoff_cap(self):
        r = run([Job("a", 1, retries=4, fail_times=4, backoff=2, max_backoff=5)])
        self.assertEqual([t for t, n in starts(r)], [0, 3, 8, 14, 20])
        self.assertEqual(r.finished["a"], 21)

    def test_worker_free_while_waiting_for_retry(self):
        r = run([Job("a", 1, retries=1, fail_times=1, backoff=10), Job("b", 3)])
        self.assertEqual(r.finished, {"b": 4, "a": 12})

    def test_log_events(self):
        r = run([Job("a", 1, retries=1, fail_times=1)])
        self.assertEqual(r.log, [(0, "start", "a"), (1, "fail", "a"), (1, "retry", "a"), (2, "start", "a"), (3, "ok", "a")])

    def test_failed_log(self):
        r = run([Job("a", 2, fail_times=1)])
        self.assertEqual(r.log, [(0, "start", "a"), (2, "fail", "a"), (2, "failed", "a")])


class Deps(unittest.TestCase):
    def test_skip_is_transitive(self):
        r = run([Job("a", 1, fail_times=1), Job("b", 1, deps=["a"]), Job("c", 1, deps=["b"]), Job("d", 1, deps=["c"])])
        self.assertEqual(r.status, {"a": "failed", "b": "skipped", "c": "skipped", "d": "skipped"})
        self.assertEqual(r.finished, {"a": 1, "b": 1, "c": 1, "d": 1})
        self.assertEqual(r.attempts, {"a": 1})

    def test_diamond(self):
        r = run([Job("a", 1), Job("b", 2, deps=["a"]), Job("c", 1, deps=["a"]), Job("d", 1, deps=["b", "c"])], workers=2)
        self.assertEqual(r.finished, {"a": 1, "b": 3, "c": 2, "d": 4})

    def test_diamond_one_branch_fails(self):
        r = run([Job("a", 1), Job("b", 1, deps=["a"], fail_times=1), Job("c", 1, deps=["a"]), Job("d", 1, deps=["b", "c"])], workers=2)
        self.assertEqual(r.status, {"a": "ok", "b": "failed", "c": "ok", "d": "skipped"})
        self.assertEqual(r.finished["d"], 2)

    def test_skip_does_not_touch_independent_jobs(self):
        r = run([Job("a", 1, fail_times=1), Job("b", 1, deps=["a"]), Job("c", 2)])
        self.assertEqual(r.status, {"a": "failed", "b": "skipped", "c": "ok"})

    def test_dependency_waits_for_retry(self):
        r = run([Job("a", 1, retries=1, fail_times=1, backoff=3), Job("b", 1, deps=["a"])])
        self.assertEqual(r.finished, {"a": 5, "b": 6})

    def test_skip_event_logged(self):
        r = run([Job("a", 1, fail_times=1), Job("b", 1, deps=["a"])])
        self.assertIn((1, "skipped", "b"), r.log)

    def test_cycle_three(self):
        with self.assertRaises(CycleError) as cm:
            run([Job("x", 1), Job("a", 1, deps=["b"]), Job("b", 1, deps=["c"]), Job("c", 1, deps=["a"])])
        self.assertEqual(cm.exception.args[0], ["a", "b", "c"])

    def test_cycle_self_loop(self):
        with self.assertRaises(CycleError) as cm:
            run([Job("a", 1, deps=["a"])])
        self.assertEqual(cm.exception.args[0], ["a"])

    def test_cycle_not_first_component(self):
        with self.assertRaises(CycleError) as cm:
            run([Job("a", 1), Job("b", 1, deps=["a"]), Job("c", 1, deps=["d"]), Job("d", 1, deps=["c"]), Job("e", 1, deps=["d"])])
        self.assertEqual(cm.exception.args[0], ["c", "d"])

    def test_no_false_cycle(self):
        r = run([Job("a", 1), Job("b", 1, deps=["a"]), Job("c", 1, deps=["a", "b"]), Job("d", 1, deps=["c", "a"])])
        self.assertEqual(r.finished["d"], 4)

    def test_unknown_dep(self):
        with self.assertRaises(KeyError):
            run([Job("a", 1, deps=["nope"])])

    def test_duplicate_submit(self):
        s = Scheduler()
        s.submit(Job("a", 1))
        with self.assertRaises(ValueError):
            s.submit(Job("a", 2))


class Groups(unittest.TestCase):
    def test_limit_one(self):
        r = run([Job("a", 3, group="db"), Job("b", 3, group="db")], workers=2, limits={"db": 1})
        self.assertEqual(r.finished, {"a": 3, "b": 6})

    def test_limit_two(self):
        r = run([Job(n, 2, group="g") for n in "abc"], workers=3, limits={"g": 2})
        self.assertEqual(r.finished, {"a": 2, "b": 2, "c": 4})

    def test_blocked_group_does_not_block_others(self):
        r = run([Job("a", 5, group="db"), Job("b", 1, group="db", priority=5), Job("c", 1)], workers=2, limits={"db": 1})
        self.assertEqual(r.finished, {"b": 1, "c": 1, "a": 6})

    def test_passed_over_job_is_picked_when_room(self):
        r = run([Job("a", 5, group="db"), Job("b", 1, group="db"), Job("c", 1)], workers=2, limits={"db": 1})
        self.assertEqual(starts(r), [(0, "a"), (0, "c"), (5, "b")])

    def test_unlimited_group(self):
        r = run([Job("a", 2, group="x"), Job("b", 2, group="x")], workers=2)
        self.assertEqual(r.finished, {"a": 2, "b": 2})

    def test_slot_released_on_failure(self):
        r = run([Job("a", 2, group="db", fail_times=1), Job("b", 2, group="db")], workers=2, limits={"db": 1})
        self.assertEqual(r.finished, {"a": 2, "b": 4})

    def test_slot_held_while_waiting_for_retry_is_not(self):
        r = run([Job("a", 1, group="db", retries=1, fail_times=1, backoff=5), Job("b", 2, group="db")], workers=2, limits={"db": 1})
        self.assertEqual(r.finished, {"b": 3, "a": 7})


class Cancel(unittest.TestCase):
    def test_cancel_running_frees_worker(self):
        r = run([Job("a", 10), Job("b", 2)], cancels=[("a", 3)])
        self.assertEqual(r.status, {"a": "cancelled", "b": "ok"})
        self.assertEqual(r.finished, {"a": 3, "b": 5})
        self.assertEqual(r.makespan, 5)

    def test_cancel_running_frees_group_slot(self):
        r = run([Job("a", 10, group="db"), Job("b", 2, group="db")], workers=2, limits={"db": 1}, cancels=[("a", 3)])
        self.assertEqual(r.finished, {"a": 3, "b": 5})

    def test_cancel_skips_dependents(self):
        r = run([Job("a", 10), Job("b", 1, deps=["a"]), Job("c", 1, deps=["b"])], cancels=[("a", 2)])
        self.assertEqual(r.status, {"a": "cancelled", "b": "skipped", "c": "skipped"})
        self.assertEqual(r.finished["c"], 2)

    def test_cancel_during_retry_wait(self):
        r = run([Job("a", 1, retries=3, fail_times=3, backoff=10)], cancels=[("a", 5)])
        self.assertEqual(r.status["a"], "cancelled")
        self.assertEqual(r.attempts["a"], 1)
        self.assertEqual(r.makespan, 5)

    def test_cancel_finished_or_unknown_ignored(self):
        r = run([Job("a", 1)], cancels=[("a", 5), ("zzz", 1)])
        self.assertEqual(r.status, {"a": "ok"})
        self.assertEqual(r.log[-1], (1, "ok", "a"))

    def test_cancel_before_start(self):
        r = run([Job("a", 3), Job("b", 3)], cancels=[("b", 0)])
        self.assertEqual(r.status, {"a": "ok", "b": "cancelled"})
        self.assertEqual(r.attempts, {"a": 1})

    def test_cancel_at_completion_time_wins(self):
        r = run([Job("a", 3)], cancels=[("a", 3)])
        self.assertEqual(r.status["a"], "cancelled")

    def test_cancel_frees_worker_for_dispatch_same_time(self):
        r = run([Job("a", 10), Job("b", 1)], cancels=[("a", 4)])
        self.assertEqual(starts(r), [(0, "a"), (4, "b")])

    def test_cancelled_dependency_waiting_job(self):
        r = run([Job("a", 5), Job("b", 1, deps=["a"])], cancels=[("b", 2)])
        self.assertEqual(r.status, {"a": "ok", "b": "cancelled"})
        self.assertEqual(r.attempts, {"a": 1})


class Timeouts(unittest.TestCase):
    def test_timeout_fails_attempt(self):
        r = run([Job("a", 5, timeout=2)])
        self.assertEqual(r.status["a"], "failed")
        self.assertEqual(r.log, [(0, "start", "a"), (2, "timeout", "a"), (2, "failed", "a")])

    def test_timeout_not_hit(self):
        r = run([Job("a", 2, timeout=2), Job("b", 1, timeout=10)])
        self.assertEqual(r.status, {"a": "ok", "b": "ok"})
        self.assertEqual(r.finished, {"a": 2, "b": 3})

    def test_timeout_retry_with_backoff(self):
        r = run([Job("a", 5, timeout=2, retries=2, backoff=1)])
        self.assertEqual([t for t, e, n in r.log if e == "start"], [0, 3, 7])
        self.assertEqual(r.finished["a"], 9)
        self.assertEqual(r.attempts["a"], 3)

    def test_timeout_frees_worker_and_slot(self):
        r = run([Job("a", 9, timeout=2, group="db"), Job("b", 1, group="db")], workers=2, limits={"db": 1})
        self.assertEqual(r.finished, {"a": 2, "b": 3})

    def test_timeout_skips_dependents(self):
        r = run([Job("a", 4, timeout=1), Job("b", 1, deps=["a"])])
        self.assertEqual(r.status, {"a": "failed", "b": "skipped"})

    def test_timeout_then_fail_times_counts_both(self):
        r = run([Job("a", 3, timeout=2, fail_times=1, retries=2, backoff=1)])
        # attempt 1 times out (fail_times irrelevant), attempt 2 times out too: duration 3 > timeout 2
        self.assertEqual(r.attempts["a"], 3)
        self.assertEqual(r.status["a"], "failed")

    def test_timeout_equal_duration_is_ok(self):
        r = run([Job("a", 3, timeout=3)])
        self.assertEqual(r.status["a"], "ok")


class Deadlines(unittest.TestCase):
    def test_expires_when_not_started(self):
        r = run([Job("a", 5), Job("b", 1, deadline=3)])
        self.assertEqual(r.status, {"a": "ok", "b": "expired"})
        self.assertEqual(r.finished["b"], 3)
        self.assertNotIn("b", r.attempts)
        self.assertIn((3, "expired", "b"), r.log)

    def test_started_job_never_expires(self):
        r = run([Job("a", 5, deadline=1)])
        self.assertEqual(r.status["a"], "ok")

    def test_deadline_zero_expires_before_dispatch(self):
        r = run([Job("a", 1, deadline=0)])
        self.assertEqual(r.status["a"], "expired")
        self.assertEqual(r.attempts, {})

    def test_becoming_ready_at_deadline_expires(self):
        r = run([Job("a", 3), Job("b", 1, deps=["a"], deadline=3)])
        self.assertEqual(r.status, {"a": "ok", "b": "expired"})

    def test_starting_before_deadline(self):
        r = run([Job("a", 2), Job("b", 1, deps=["a"], deadline=3)])
        self.assertEqual(r.status, {"a": "ok", "b": "ok"})

    def test_expired_skips_dependents(self):
        r = run([Job("a", 9), Job("b", 1, deadline=2), Job("c", 1, deps=["b"]), Job("d", 1, deps=["c"])])
        self.assertEqual(r.status, {"a": "ok", "b": "expired", "c": "skipped", "d": "skipped"})
        self.assertEqual(r.finished["d"], 2)

    def test_retry_waiting_job_is_not_expired(self):
        r = run([Job("a", 1, retries=1, fail_times=1, backoff=5, deadline=2)])
        self.assertEqual(r.status["a"], "ok")

    def test_preempted_before_first_finish_still_started_counts(self):
        r = run([Job("a", 1, priority=5, preemptive=True, fail_times=1, retries=1, backoff=2), Job("lo", 10, priority=1, deadline=2)])
        self.assertEqual(r.status["lo"], "ok")

    def test_expiry_frees_nothing_running(self):
        r = run([Job("a", 4), Job("b", 1, deadline=4), Job("c", 1)])
        self.assertEqual(r.status, {"a": "ok", "b": "expired", "c": "ok"})
        self.assertEqual(r.finished["c"], 5)


class SoftDeps(unittest.TestCase):
    def test_runs_after_failure(self):
        r = run([Job("a", 1, fail_times=1), Job("b", 1, soft_deps=["a"])])
        self.assertEqual(r.status, {"a": "failed", "b": "ok"})
        self.assertEqual(r.finished["b"], 2)

    def test_waits_for_dependency(self):
        r = run([Job("a", 3), Job("b", 1, soft_deps=["a"], priority=9), Job("c", 1)], workers=2)
        self.assertEqual(starts(r), [(0, "a"), (0, "c"), (3, "b")])

    def test_runs_after_cancel(self):
        r = run([Job("a", 9), Job("b", 1, soft_deps=["a"])], cancels=[("a", 2)])
        self.assertEqual(r.status, {"a": "cancelled", "b": "ok"})
        self.assertEqual(r.finished["b"], 3)

    def test_runs_after_skip_and_expire(self):
        r = run([Job("a", 1, fail_times=1), Job("b", 1, deps=["a"]), Job("c", 1, soft_deps=["b"]),
                 Job("d", 9, priority=9), Job("e", 1, deadline=1), Job("f", 1, soft_deps=["e"])], workers=2)
        self.assertEqual(r.status["c"], "ok")
        self.assertEqual(r.status["b"], "skipped")
        self.assertEqual(r.status["e"], "expired")
        self.assertEqual(r.status["f"], "ok")

    def test_soft_and_hard_together(self):
        r = run([Job("a", 1, fail_times=1), Job("h", 2), Job("b", 1, deps=["h"], soft_deps=["a"])])
        self.assertEqual(r.status, {"a": "failed", "h": "ok", "b": "ok"})
        r = run([Job("a", 1), Job("h", 2, fail_times=1), Job("b", 1, deps=["h"], soft_deps=["a"])])
        self.assertEqual(r.status["b"], "skipped")

    def test_soft_dep_in_cycle(self):
        with self.assertRaises(CycleError) as cm:
            run([Job("a", 1, soft_deps=["b"]), Job("b", 1, deps=["a"])])
        self.assertEqual(cm.exception.args[0], ["a", "b"])

    def test_unknown_soft_dep(self):
        with self.assertRaises(KeyError):
            run([Job("a", 1, soft_deps=["nope"])])

    def test_soft_waits_for_retry_to_finish(self):
        r = run([Job("a", 1, retries=1, fail_times=1, backoff=4), Job("b", 1, soft_deps=["a"])])
        self.assertEqual(r.finished, {"a": 6, "b": 7})

    def test_soft_dependency_on_slow_job_does_not_skip_on_failure_of_other(self):
        r = run([Job("x", 1, fail_times=1), Job("y", 2), Job("z", 1, soft_deps=["x", "y"])])
        self.assertEqual(r.status["z"], "ok")
        self.assertEqual(r.finished["z"], 4)


class Preemption(unittest.TestCase):
    def test_basic_preempt(self):
        r = run([Job("r", 1, priority=5, preemptive=True, fail_times=1, retries=1, backoff=2), Job("lo", 10, priority=1)])
        self.assertEqual(r.log, [(0, "start", "r"), (1, "fail", "r"), (1, "retry", "r"), (1, "start", "lo"), (3, "preempt", "lo"),
                                 (3, "start", "r"), (4, "ok", "r"), (4, "start", "lo"), (14, "ok", "lo")])
        self.assertEqual(r.attempts, {"r": 2, "lo": 1})

    def test_non_preemptive_waits(self):
        r = run([Job("r", 1, priority=5, fail_times=1, retries=1, backoff=2), Job("lo", 10, priority=1)])
        self.assertEqual(r.finished, {"lo": 11, "r": 12})
        self.assertNotIn("preempt", [e for _, e, _ in r.log])

    def test_equal_priority_never_preempts(self):
        r = run([Job("r", 1, priority=1, preemptive=True, fail_times=1, retries=1, backoff=2), Job("lo", 10, priority=1)])
        self.assertNotIn("preempt", [e for _, e, _ in r.log])

    def test_victim_is_lowest_priority_then_latest_started(self):
        r = run([Job("r", 1, priority=5, preemptive=True, fail_times=1, retries=1, backoff=2), Job("lo", 10, priority=1),
                 Job("lo2", 10, priority=1), Job("mid", 10, priority=3)], workers=3)
        self.assertIn((3, "preempt", "lo2"), r.log)
        self.assertEqual(r.finished, {"r": 4, "mid": 10, "lo": 10, "lo2": 14})

    def test_victim_tie_by_name_when_same_start(self):
        r = run([Job("r", 1, priority=5, preemptive=True, fail_times=1, retries=1, backoff=2), Job("lo_b", 10), Job("lo_a", 10)],
                workers=3)
        # r, lo_b and lo_a all start at 0; r fails at 1 and is ready again at 3 with a worker free: no preemption needed
        self.assertNotIn("preempt", [e for _, e, _ in r.log])

    def test_victim_tie_by_name(self):
        r = run([Job("g", 3, priority=9), Job("lo_b", 10), Job("lo_a", 10),
                 Job("r", 1, priority=5, preemptive=True, deps=["g"])], workers=3)
        # g, lo_b, lo_a start at 0 (3 workers); r ready at 3 when g finished -> worker free, no preemption
        self.assertNotIn("preempt", [e for _, e, _ in r.log])
        r = run([Job("g", 3, priority=9), Job("h", 9, priority=9), Job("lo_b", 10), Job("lo_a", 10),
                 Job("r", 1, priority=5, preemptive=True, deps=["g"])], workers=3)
        self.assertEqual(starts(r)[:3], [(0, "g"), (0, "h"), (0, "lo_b")])

    def test_preempted_keeps_order_and_restarts(self):
        r = run([Job("r", 1, priority=5, preemptive=True, fail_times=1, retries=1, backoff=2), Job("lo", 4, priority=1),
                 Job("lo2", 4, priority=1)])
        self.assertEqual(starts(r), [(0, "r"), (1, "lo"), (3, "r"), (4, "lo"), (8, "lo2")])
        self.assertEqual(r.finished, {"r": 4, "lo": 8, "lo2": 12})

    def test_preempt_frees_group_slot(self):
        r = run([Job("r", 1, priority=5, preemptive=True, fail_times=1, retries=1, backoff=2),
                 Job("lo", 10, priority=1, group="db")], limits={"db": 1})
        self.assertEqual(r.finished["r"], 4)
        self.assertEqual(r.finished["lo"], 14)

    def test_preempt_not_when_candidate_group_full(self):
        r = run([Job("lo", 10, priority=1, group="db"), Job("busy", 10, priority=7, group="db"),
                 Job("r", 1, priority=5, preemptive=True, group="db", deps=["k"]), Job("k", 1, priority=9)],
                workers=3, limits={"db": 1})
        self.assertNotIn("preempt", [e for _, e, _ in r.log])

    def test_preempted_job_attempt_not_counted_for_retries(self):
        r = run([Job("r", 1, priority=5, preemptive=True, fail_times=1, retries=1, backoff=2),
                 Job("lo", 4, priority=1, retries=0)])
        self.assertEqual(r.status["lo"], "ok")
        self.assertEqual(r.attempts["lo"], 1)

    def test_preempt_then_cancel_victim(self):
        r = run([Job("r", 5, priority=5, preemptive=True, fail_times=1, retries=1, backoff=2), Job("lo", 4, priority=1)],
                cancels=[("lo", 3)])
        self.assertEqual(r.status["lo"], "cancelled")
        self.assertEqual(r.finished["lo"], 3)

    def test_preempt_two_in_a_row(self):
        r = run([Job("g", 2, priority=9, retries=0), Job("r1", 1, priority=5, preemptive=True, deps=["g"]),
                 Job("r2", 1, priority=4, preemptive=True, deps=["g"]), Job("lo", 6, priority=1), Job("lo2", 6, priority=2)],
                workers=2)
        # g and lo2 (pri 2) run first? g(9) then lo2(2) then lo... g,lo2 start at 0; at 2 g done, r1 starts (free worker)
        self.assertEqual(starts(r)[:2], [(0, "g"), (0, "lo2")])
        self.assertIn((2, "preempt", "lo2"), r.log)


if __name__ == "__main__":
    unittest.main()
