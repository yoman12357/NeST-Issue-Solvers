.. SPDX-License-Identifier: GPL-2.0-only
    Copyright (c) 2019-2021 NITK Surathkal

Introduction to Developer docs
==============================

Developer docs is primarily for developers interested in contributing to NeST.
It gives a peak into the internal structure of NeST that can be useful for
new contributors.

Before we proceed, let's clear one thing. NeST is a wrapper around linux
network namespaces and various other networking utilities.

For network namespaces, it provides APIs to:

1. Create network namespaces
2. Add network interfaces to namespaces
3. Assign addresses to interfaces
4. Add routes in interfaces, etc

In NeST, we abstract upon network namespaces and instead call them ``Node``.
This is done so that users don't need to know about network namespaces to use
NeST.

Using the above APIs, users can build complex network topologies. NeST provides
APIs over various network utilities like ``netperf``, ``iperf3``, ``ping``, etc
so that users can run network traffic on their built topologies. These APIs
allow users to run network experiments on their built topologies. And, NeST uses
``iproute2`` tools like ``ss`` (socket stats), ``tc`` (traffic control) so that
users can obtain stats and plots from the network experiment they run.

.. _network-namespaces:

Network namespaces
------------------

A Linux network namespace gives a process its own set of network
interfaces, routing tables, and socket port bindings. NeST uses one
namespace per node to give each node a separate network stack on the
same Linux kernel.

Creating a ``Node`` creates a named namespace and brings up its loopback
interface. The name you pass to ``Node()`` is the label used in NeST.
Use ``node.id`` with Linux tools to refer to the namespace NeST created.

``connect()`` creates a paired set of virtual Ethernet (veth) interfaces
and puts one end in each node's namespace. A packet sent on one end
arrives at the other. The example below assigns an address to each end
and uses ``ip -n`` to show each namespace's interfaces.

.. code-block:: python

    from subprocess import run

    from nest.topology import Node, connect

    left = Node("h1")
    right = Node("h2")
    left_if, right_if = connect(left, right)
    left_if.set_address("192.0.2.1/30")
    right_if.set_address("192.0.2.2/30")

    for node in (left, right):
        print(f"{node.name}: namespace {node.id}", flush=True)
        run(["ip", "-n", node.id, "-brief", "address"], check=True)

    peer_address = right_if.get_address(ipv6=False)
    if not left.ping(peer_address, packets=1, verbose=0):
        raise SystemExit("Ping between namespaces failed.")
    print("Ping between namespaces succeeded.")

Save the example as ``namespace_example.py``. From a checkout with NeST
installed in ``.venv``, run it with namespace privileges.

.. code-block:: bash

    sudo .venv/bin/python namespace_example.py

The output for ``h1`` shows its loopback interface and ``192.0.2.1/30``.
The output for ``h2`` shows its loopback interface and ``192.0.2.2/30``.
Use ``sudo ip netns list`` to inspect the named namespaces while a
program is running. NeST deletes its namespaces at exit by default.
See :ref:`NeST always deletes the network namespaces it creates. How do I disable this?`
to keep them for inspection.

Further reading

* `network_namespaces(7) <https://man7.org/linux/man-pages/man7/network_namespaces.7.html>`_
  describes the network resources a namespace isolates.
* `veth(4) <https://man7.org/linux/man-pages/man4/veth.4.html>`_
  describes how virtual Ethernet pairs connect namespaces.
* `ip-netns(8) <https://man7.org/linux/man-pages/man8/ip-netns.8.html>`_
  explains how to inspect and manage named namespaces.
