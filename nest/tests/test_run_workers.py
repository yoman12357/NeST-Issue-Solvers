# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2026 NITK Surathkal

"""Tests for reporting child process failures in experiments."""

import math
import sys
import unittest
from io import BytesIO
from multiprocessing import Process
from subprocess import TimeoutExpired
from unittest.mock import patch

from nest.engine import exec_exp_commands, run_exp_ping
from nest.experiment.parser.coap import CoAPRunner
from nest.experiment.parser.iperf3 import Iperf3Runner
from nest.experiment.parser.runnerbase import Runner
from nest.experiment.plotter.mpeg_dash import plot_mpeg_dash
from nest.experiment.run_exp import run_workers


def fail_command(out, err):
    """Stand in for a collector whose executable exits unsuccessfully."""
    err.write(b"collector failed")
    return 2


def run_failed_collector():
    Runner("n1", 0, 1).run(fail_command, "Collecting stats")


def parse_invalid_coap():
    runner = CoAPRunner("n1", "::1", {}, 1, 0)
    runner.out.write(b"invalid JSON")
    runner.parse()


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

    def test_experiment_workers_propagate_real_failures(self):
        video = {"video": [{}, {}], "audio": [{"audio_enabled": False}]}
        for phase, target, args in (
            ("Traffic collection", run_failed_collector, ()),
            ("Parsing", parse_invalid_coap, ()),
            ("Plotting", plot_mpeg_dash, ({"n1": [{"::1": video}]},)),
        ):
            with self.subTest(phase=phase):
                worker = Process(name=target.__name__, target=target, args=args)
                with self.assertRaisesRegex(
                    RuntimeError, f"{phase} workers failed: {worker.name}"
                ):
                    run_workers([worker], phase=phase)

    def test_iperf_retry_preserves_output_for_the_parser(self):
        runner = Iperf3Runner("n1", "::1", None, 1, 0, 2, "n2", "tcp")
        runner.setup_iperf3_client({})
        original_output = runner.out
        attempts = iter([(1, b'{"error":"server busy"}'), (0, b'{"end":{}}')])

        def client(*args):
            status, data = next(attempts)
            args[-2].write(data)
            return status

        with (
            patch("nest.experiment.parser.iperf3.run_iperf_client", side_effect=client),
            patch("nest.experiment.parser.iperf3.sleep"),
        ):
            runner.run()
        original_output.seek(0)
        self.assertEqual(original_output.read(), b'{"end":{}}')

    def test_ping_loss_is_a_measurement_but_launch_failure_is_an_error(self):
        with patch("nest.engine.ping.exec_exp_commands", return_value=1):
            output = BytesIO()
            self.assertEqual(run_exp_ping("n1", "::1", 1, True, output, BytesIO()), 1)
            output.write(b"1 packets transmitted, 0 received, 100% packet loss")
            self.assertEqual(run_exp_ping("n1", "::1", 1, True, output, BytesIO()), 0)

    def test_planned_duration_only_accepts_an_actual_timeout(self):
        with patch("nest.engine.exec.Popen") as launch:
            proc = launch.return_value.__enter__.return_value
            proc.returncode = 2
            self.assertEqual(
                exec_exp_commands("player", timeout=5, duration_limit=True), 2
            )
            proc.communicate.side_effect = TimeoutExpired("player", 5)
            self.assertEqual(
                exec_exp_commands("player", timeout=5, duration_limit=True), 0
            )
            proc.kill.assert_called_once()
            proc.wait.assert_called_once()
