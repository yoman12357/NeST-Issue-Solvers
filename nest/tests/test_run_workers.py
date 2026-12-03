# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2026 NITK Surathkal

"""Tests for reporting child process failures in experiments."""

import math
import sys
import unittest
from multiprocessing import Process

from nest.experiment.run_exp import run_workers


class TestRunWorkers(unittest.TestCase):
    """Check how worker exit statuses reach the experiment."""

    def test_reports_failed_parser_and_plotter_workers(self):
        """Report the phase, worker names, and exit statuses."""
        for phase in ("Parsing", "Plotting"):
            with self.subTest(phase=phase):
                workers = [
                    Process(name="raised-error", target=math.sqrt, args=(-1,)),
                    Process(name="nonzero-exit", target=sys.exit, args=(3,)),
                ]

                with self.assertRaisesRegex(
                    RuntimeError,
                    rf"{phase} workers failed: raised-error \(exit code 1\), "
                    r"nonzero-exit \(exit code 3\)",
                ):
                    run_workers(workers, phase=phase)

    def test_accepts_successful_workers(self):
        """Allow the experiment to continue after successful workers."""
        worker = Process(target=math.sqrt, args=(4,))

        run_workers([worker], phase="Parsing")

        self.assertEqual(worker.exitcode, 0)
