# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2026 NITK Surathkal

"""Tests for checking listening ports in a Linux network namespace."""

import socket
import unittest
from unittest.mock import patch

from nest.clean_up import delete_namespaces
from nest.engine.util import is_port_free
from nest.engine.vpn.server import run_ovpn_server
from nest.topology import Node
from nest.topology_map import TopologyMap


class TestNamespacePort(unittest.TestCase):
    """Check port detection and its use by the OpenVPN launcher."""

    def setUp(self):
        self.addCleanup(TopologyMap.delete_all_mapping)
        self.addCleanup(delete_namespaces)
        self.server = Node("srv")

    def test_tcp_listener_occupies_port_only_in_its_namespace(self):
        """Detect a listening TCP port until the socket closes."""
        peer = Node("h2")

        with self.server, socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            port = listener.getsockname()[1]

            self.assertFalse(is_port_free(self.server.id, port))
            self.assertFalse(is_port_free(self.server.id, port, "tcp"))
            self.assertTrue(is_port_free(self.server.id, port, "udp"))
            self.assertTrue(is_port_free(peer.id, port))

        self.assertTrue(is_port_free(self.server.id, port))

    def test_bound_udp_socket_occupies_port(self):
        """Detect a UDP socket bound to the local port."""
        with self.server, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as listener:
            listener.bind(("127.0.0.1", 0))
            self.assertFalse(is_port_free(self.server.id, listener.getsockname()[1]))

    def test_vpn_rejects_occupied_port(self):
        """Reject a port in use before launching OpenVPN."""
        with self.server, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]

            with patch(
                "nest.engine.vpn.server.exec_subprocess_in_background",
                side_effect=AssertionError("OpenVPN would start on an occupied port"),
            ):
                with self.assertRaisesRegex(
                    ValueError, f"UDP port {port} is already in use"
                ):
                    run_ovpn_server(
                        self.server.id,
                        "server",
                        "10.200.0.0",
                        "255.255.255.0",
                        "udp",
                        port,
                    )
