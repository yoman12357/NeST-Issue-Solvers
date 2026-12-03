# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2026 NITK Surathkal

"""Check Linux commands emitted by the NeST engine."""

import unittest
from unittest.mock import patch

from nest.engine import ip_link, ip_netns
from nest import engine
from nest.engine.iterators import run_tc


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

    def test_address_and_route_commands(self):
        """Keep the prefix, gateway and outgoing interface in the right positions."""
        engine.assign_ip("n1", "v1", "2001:db8::1/64")
        engine.add_route("n1", "2001:db8:2::/64", "2001:db8::2", "v1")
        engine.delete_ip("n1", "v1", "2001:db8::1/64")
        self.assert_commands(
            "ip netns exec n1 ip address add 2001:db8::1/64 dev v1",
            "ip netns exec n1 ip route add 2001:db8:2::/64 via 2001:db8::2 dev v1",
            "ip netns exec n1 ip address del 2001:db8::1/64 dev v1",
        )

    def test_shaping_commands(self):
        engine.add_qdisc("n1", "v1", "htb", "root", "1:", default="1")
        engine.add_class("n1", "v1", "1:", "htb", "1:1", rate="10mbit")
        engine.replace_qdisc("n1", "ifb1", "fq_codel", "1:1", "12:", limit="100")
        engine.add_filter(
            "n1",
            "v1",
            "all",
            "1",
            "u32",
            parent="1:",
            match="u32 0 0",
            action="mirred",
            egress="redirect",
            dev="ifb1",
        )
        self.assert_commands(
            "tc -n n1 qdisc add dev v1 root handle 1: htb default 1",
            "tc -n n1 class add dev v1 parent 1: classid 1:1 htb rate 10mbit",
            "tc -n n1 qdisc replace dev ifb1 parent 1:1 handle 12: fq_codel limit 100",
            "tc -n n1 filter add dev v1 parent 1: protocol all prio 1 u32 "
            "match u32 0 0 action mirred egress redirect dev ifb1",
        )

    def test_ping_and_traffic_collection_commands(self):
        self.assertTrue(
            engine.ping("n1", "2001:db8::2", 2, 3, ipv6=True, live_output=False)
        )
        status = run_tc("n1", "/tools/tc.sh", "ifb1", 7, out=None, err=None)
        self.assertEqual(status, 0)
        self.assert_commands(
            "ip netns exec n1 ping -6 -l 2 -c 3 2001:db8::2",
            "ip netns exec n1 /bin/bash /tools/tc.sh ifb1 7",
        )

    def test_ipv4_forwarding_only(self):
        engine.en_ip_forwarding("router", ipv4=True, ipv6=False)
        self.assert_commands("ip netns exec router sysctl -w net.ipv4.ip_forward=1")
