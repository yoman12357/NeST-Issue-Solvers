# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2026 NITK Surathkal

"""Tests for loading the plotter's paper style."""

import unittest
from importlib import reload
from unittest.mock import patch

import matplotlib
from matplotlib import style

from nest.experiment import plotter


class TestPlotterStyle(unittest.TestCase):
    """Check the effective style with and without Matplotlib's paper style."""

    def test_uses_matplotlib_paper_style_when_available(self):
        """Use the installed style settings when the style name resolves."""
        paper_style = {"figure.figsize": [7.0, 5.0]}
        with (
            matplotlib.rc_context(),
            patch.dict(style.library, {"seaborn-v0_8-paper": paper_style}),
        ):
            reload(plotter)
            self.assertEqual(matplotlib.rcParams["figure.figsize"], [7.0, 5.0])

    def test_uses_bundled_paper_style_when_unavailable(self):
        """Load the bundled settings when Matplotlib lacks the paper style."""
        with matplotlib.rc_context({"figure.figsize": [1.0, 1.0]}), patch.dict(
            style.library
        ):
            style.library.pop("seaborn-v0_8-paper", None)
            reload(plotter)
            self.assertEqual(matplotlib.rcParams["figure.figsize"], [6.4, 4.4])
