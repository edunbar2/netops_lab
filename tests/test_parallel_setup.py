import threading
import time
import unittest

from netops_labs.consoles.parallel import run_at_once


class RunAtOnceTests(unittest.TestCase):
    def test_runs_no_more_than_allowed_and_keeps_the_order(self):
        running = []
        most = []
        lock = threading.Lock()

        def job(number):
            with lock:
                running.append(number)
                most.append(len(running))
            time.sleep(0.05 * (3 - number % 3))
            with lock:
                running.remove(number)
            return number

        results = run_at_once([lambda number=number: job(number) for number in range(7)], at_once=3)

        self.assertEqual(results, list(range(7)))
        self.assertEqual(max(most), 3)

    def test_every_job_finishes_before_the_first_error_is_raised(self):
        finished = []

        def fail(message):
            raise ValueError(message)

        def slow():
            time.sleep(0.1)
            finished.append(True)

        with self.assertRaisesRegex(ValueError, "first"):
            run_at_once([lambda: fail("first"), lambda: fail("second"), slow])
        self.assertEqual(finished, [True])


if __name__ == "__main__":
    unittest.main()
