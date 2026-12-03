# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2026 NITK Surathkal

"""Regression tests for traffic control plots."""

import math
import os
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from nest import config
from nest.experiment.pack import Pack
from nest.experiment.plotter.tc import _extract_from_tc_stats, plot_tc


class TestTcPlotter(unittest.TestCase):
    """Check how qdisc samples turn into plot series."""

    def test_extracts_qdisc_stats_with_missing_samples(self):
        """Keep each metric aligned with timestamps when fields are absent."""
        stats = [
            {"kind": "fq_codel", "timestamp": "10", "packets": 1, "memory_used": 2048},
            {"kind": "fq_codel", "timestamp": "11", "packets": 2, "new_flow_count": 1},
            {
                "kind": "fq_codel",
                "timestamp": "12",
                "packets": 3,
                "memory_used": 4096,
                "new_flow_count": 2,
            },
        ]

        qdisc, timestamps, metrics = _extract_from_tc_stats(stats, "n1", "eth0")

        self.assertEqual(qdisc, "fq_codel")
        self.assertEqual(timestamps, [0.0, 1.0, 2.0])
        self.assertEqual(metrics["packets"], [1, 2, 3])
        self.assertEqual(metrics["memory_used"][::2], [2048, 4096])
        self.assertTrue(math.isnan(metrics["memory_used"][1]))
        self.assertTrue(math.isnan(metrics["new_flow_count"][0]))
        self.assertEqual(metrics["new_flow_count"][1:], [1, 2])

    @unittest.skipUnless(shutil.which("gnuplot"), "Gnuplot is unavailable")
    def test_plots_qdisc_metric_with_one_observation_in_gnuplot(self):
        """Render a single measurement without spline interpolation."""
        stats = [
            {"kind": "fq_codel", "timestamp": "10", "memory_used": 2048},
            {"kind": "fq_codel", "timestamp": "11"},
            {"kind": "fq_codel", "timestamp": "12"},
        ]
        self.addCleanup(
            config.set_value, "enable_gnuplot", config.get_value("enable_gnuplot")
        )
        config.set_value("enable_gnuplot", True)

        with TemporaryDirectory(dir=".") as directory:
            with patch.object(Pack, "FOLDER", os.path.relpath(directory)):
                plot_tc({"n1": [{"eth0": {"1:": stats}}]})

            artifact = Path(directory, "tc", "n1_eth0_fq_codel_memory_used.eps")
            self.assertTrue(artifact.read_bytes().startswith(b"%!PS"))
            script = artifact.with_suffix(".plt").read_text()
            self.assertIn("using 1:2", script)
            self.assertIn("with points", script)

    def test_isolated_matplotlib_measurement_has_a_marker(self):
        stats = [
            {"kind": "fq_codel", "timestamp": "10"},
            {"kind": "fq_codel", "timestamp": "11", "memory_used": 128},
            {"kind": "fq_codel", "timestamp": "12"},
        ]
        with (
            patch(
                "nest.experiment.plotter.tc.config.get_value",
                side_effect=lambda key: key == "enable_matplot",
            ),
            patch.object(Pack, "dump_datfile"),
            patch.object(Pack, "dump_plot") as save,
        ):
            plot_tc({"n1": [{"eth0": {"1:": stats}}]})
        line = save.call_args.args[2].axes[0].lines[0]
        self.assertEqual(line.get_marker(), "o")
        first, measurement, last = line.get_ydata()
        self.assertTrue(math.isnan(first) and math.isnan(last))
        self.assertEqual(measurement, 128)
