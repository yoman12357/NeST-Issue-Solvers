# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2026 NITK Surathkal

"""Tests for checking FQ-PIE support before configuring an interface."""

import unittest
from subprocess import CompletedProcess
from unittest.mock import patch

from nest.topology import Node, connect
from nest.topology_map import TopologyMap


class TestFqPieSupport(unittest.TestCase):
    """Exercise the public interface methods with controlled tc responses."""

    def setUp(self):
        self.addCleanup(TopologyMap.delete_all_mapping)
        self.popen = self.enterContext(patch("nest.engine.exec.Popen", autospec=True))
        process = self.popen.return_value.__enter__.return_value
        process.communicate.return_value = (b"", b"")
        process.returncode = 0
        self.interface, _ = connect(Node("h1"), Node("h2"))
        self.popen.reset_mock()

        self.tc = self.enterContext(patch("subprocess.run", autospec=True))
        self.tc.return_value = CompletedProcess(
            [],
            1,
            'Unknown qdisc "fq_pie", hence option "help" is unparsable\n',
        )

    def test_set_qdisc_rejects_unsupported_fq_pie_before_configuration(self):
        """Reject an unsupported queue discipline before creating its IFB."""
        with self.assertRaisesRegex(RuntimeError, "iproute2.*fq_pie"):
            self.interface.set_qdisc("fq_pie")

        self.popen.assert_not_called()

    def test_set_attributes_rejects_unsupported_fq_pie_before_configuration(self):
        """Reject unsupported FQ-PIE before applying bandwidth or delay."""
        with self.assertRaisesRegex(RuntimeError, "iproute2.*fq_pie"):
            self.interface.set_attributes("10mbit", "10ms", "fq_pie")

        self.popen.assert_not_called()

    def test_set_attributes_accepts_fq_pie_help(self):
        """Accept tc's FQ-PIE help even though it exits with status one."""
        self.tc.return_value = CompletedProcess(
            [], 1, "Usage: ... fq_pie [ limit PACKETS ] [ flows NUMBER ]\n"
        )

        self.interface.set_attributes("10mbit", "10ms", "fq_pie")

        self.tc.assert_called_once()
        self.assertEqual(
            self.tc.call_args.args[0], ["tc", "qdisc", "add", "fq_pie", "help"]
        )
        self.assertEqual(self.interface.get_qdisc().qdisc, "fq_pie")

    def test_other_qdiscs_skip_the_fq_pie_check(self):
        """Keep other queue disciplines independent of the FQ-PIE probe."""
        self.interface.set_qdisc("fq_codel")

        self.tc.assert_not_called()
        self.assertEqual(self.interface.get_qdisc().qdisc, "fq_codel")
