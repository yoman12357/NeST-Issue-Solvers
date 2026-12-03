# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2026 NITK Surathkal

"""Check the commands emitted by NeST's namespace and link helpers."""

import unittest
from unittest.mock import patch

from nest.engine import ip_link, ip_netns


class TestEngineNetworkCommands(unittest.TestCase):
    """Record subprocess arguments without changing the network."""

    def setUp(self):
        self.popen = self.enterContext(patch("nest.engine.exec.Popen", autospec=True))
        process = self.popen.return_value.__enter__.return_value
        process.communicate.return_value = (b"", b"")
        process.returncode = 0

    def assert_commands(self, *commands, shell=False):
        """Check the complete command sequence and shell mode."""
        actual = [
            (invocation.args[0], invocation.kwargs.get("shell", False))
            for invocation in self.popen.call_args_list
        ]
        expected = [
            (command if shell else command.split(), shell) for command in commands
        ]
        self.assertEqual(actual, expected)

    def test_create_namespace(self):
        """Pass the namespace name to ip netns add."""
        ip_netns.create_ns("ns-left")

        self.assert_commands("ip netns add ns-left")

    def test_delete_namespace(self):
        """Pass the namespace name to ip netns del."""
        ip_netns.delete_ns("ns-right")

        self.assert_commands("ip netns del ns-right")

    def test_cleanup_uses_the_target_namespace_for_process_lookup(self):
        """Use shell substitution to obtain PIDs from the target namespace."""
        ip_netns.kill_all_processes("ns-left")

        self.assert_commands("kill $(ip netns pids ns-left)", shell=True)

    def test_setup_veth_moves_and_enables_both_ends(self):
        """Create the pair, move both ends, and bring each end up in its namespace."""
        ip_link.setup_veth("ns-left", "ns-right", "veth-left", "veth-right")

        self.assert_commands(
            "ip link add veth-left type veth peer name veth-right",
            "ip link set veth-left netns ns-left",
            "ip link set veth-right netns ns-right",
            "ip netns exec ns-left ip link set dev veth-left up",
            "ip netns exec ns-right ip link set dev veth-right up",
        )

    def test_setup_ifb_moves_and_enables_the_device(self):
        """Create the IFB before moving it into the target namespace."""
        ip_link.setup_ifb("ns-left", "ifb-left")

        self.assert_commands(
            "ip link add ifb-left type ifb",
            "ip link set ifb-left netns ns-left",
            "ip netns exec ns-left ip link set dev ifb-left up",
        )

    def test_set_interface_mode_in_the_target_namespace(self):
        """Apply the requested mode to the interface in its namespace."""
        ip_link.set_interface_mode("ns-right", "veth-right", "down")

        self.assert_commands("ip netns exec ns-right ip link set dev veth-right down")
