# Check the NeST fixes on Linux

## Set up the checkout

Use Ubuntu 24.04 or later on a Linux machine with Python 3.12 or newer and sudo access. NeST uses Linux network namespaces. The IFB test also needs kernel support for IFB and FQ-CoDel.

```bash
sudo apt update
sudo apt install git python3 python3-venv iproute2 iputils-ping gnuplot-nox kmod

git clone --branch main https://github.com/yoman12357/NeST-Issue-Solvers.git
cd NeST-Issue-Solvers
python3 --version
python3 -m venv .venv
.venv/bin/python -m pip install -e . pytest
```

## Run all issue-specific tests together

Run this command from the repository root.

```bash
sudo env MPLBACKEND=Agg .venv/bin/python -m pytest -q -ra \
  nest/tests/test_plotter_tc.py \
  nest/tests/test_topology.py::TestTopology::test_qdisc_processes_outgoing_packets_on_ifb \
  nest/tests/test_run_workers.py \
  nest/tests/test_plotter_style.py \
  nest/tests/test_engine_port.py \
  nest/tests/test_engine_netns.py \
  nest/tests/test_fq_pie.py
```

Expect **31 passed** with the listed prerequisites installed. A skip in the Gnuplot test indicates that Gnuplot was unavailable to the test process. Install `gnuplot-nox` and repeat the check. The documentation checks follow below.

| Issue | What the tests check |
| --- | --- |
| [#161](https://gitlab.com/nitk-nest/nest/-/work_items/161) | Missing FQ-CoDel statistics leave gaps at the right timestamps. Gnuplot can render a metric with one measurement. |
| [#209](https://gitlab.com/nitk-nest/nest/-/work_items/209) | Check both HTB roots and rates, the netem and FQ-CoDel leaves, the egress redirect target, and the IFB packet counter during a ping. |
| [#192](https://gitlab.com/nitk-nest/nest/-/work_items/192) | A failed traffic command, malformed CoAP output, or a plotting error reaches the parent. A successful iperf3 retry preserves the output for parsing. |

## Check the IFB developer docs

For [#168](https://gitlab.com/nitk-nest/nest/-/work_items/168), build the
developer docs from the repository root. Use the virtual environment
from the setup above.

```bash
.venv/bin/python -m pip install -r docs/doc_requirements.txt
(cd docs && sudo env MPLBACKEND=Agg ../.venv/bin/python -m sphinx -b html source build/html)
```

Open `docs/build/html/developer/architecture.html#traffic-shaping-with-ifb`.
The packet-path diagram should show the redirect from the sending veth to
the IFB, the selected qdisc on the IFB, and `netem` on the sending veth.

## Check the network namespace docs

For [#113](https://gitlab.com/nitk-nest/nest/-/work_items/113), use the docs
build above and open `docs/build/html/developer/introduction.html#network-namespaces`.
Check that the three Linux manual links appear under **Further reading**.
Run the two-node example from that section. Expect a separate interface
listing for each node and the message `Ping between namespaces succeeded.`

## Check running NeST with sudo

For [#231](https://gitlab.com/nitk-nest/nest/-/work_items/231), run the
point-to-point example from the repository root with the virtual
environment from the setup above.

```bash
sudo .venv/bin/python examples/basic-examples/point-to-point-1.py
```

Expect five packets transmitted, five received, and `0% packet loss`.
Use the docs build above to review the guidance on `sudo -E` at
`docs/build/html/user/install.html#running-nest-with-sudo`.
Follow the same link from the tutorial and FAQ. From the repository README,
follow the examples link to the installation guide.

## Check the Matplotlib paper style

For [#262](https://gitlab.com/nitk-nest/nest/-/work_items/262), run these
tests from the repository root with the virtual environment from the
setup above.

```bash
sudo env MPLBACKEND=Agg .venv/bin/python -m pytest -q nest/tests/test_plotter_style.py
```

Expect **2 passed**. The tests check that NeST prefers the Matplotlib
paper style when it is available and loads its bundled copy otherwise.

## Check the shared namespace port helper

For [#280](https://gitlab.com/nitk-nest/nest/-/work_items/280), run the port
checks from the repository root. They use `ss` from `iproute2`.

```bash
sudo env MPLBACKEND=Agg .venv/bin/python -m pytest -q nest/tests/test_engine_port.py
```

Expect **3 passed**. The tests cover TCP and UDP ports, isolation between
namespaces, and rejection of an occupied port before OpenVPN starts.

## Check the engine commands

For [#238](https://gitlab.com/nitk-nest/nest/-/work_items/238),
run the command tests from the repository root.

```bash
sudo env MPLBACKEND=Agg .venv/bin/python -m pytest -q nest/tests/test_engine_netns.py
```

Expect **10 passed**. The tests record commands for namespaces, links, addresses,
routes, qdiscs, HTB classes, redirect filters, ping, statistics collection, and forwarding.

## Check FQ-PIE support detection

For [#155](https://gitlab.com/nitk-nest/nest/-/work_items/155), run the
FQ-PIE tests from the repository root.

```bash
sudo env MPLBACKEND=Agg .venv/bin/python -m pytest -q nest/tests/test_fq_pie.py
```

Expect **6 passed**. The tests cover both interface APIs, a direct IFB call,
and the case where `tc` recognizes FQ-PIE but the kernel rejects a replacement.
In that case the previous queue must remain installed.

To check the installed `tc` directly, run `tc qdisc add fq_pie help`.
An FQ-PIE usage message confirms that the installed tool recognizes the
options. The kernel also needs FQ-PIE support to install the queue.

On a host that provides the FQ-PIE kernel scheduler, check the actual
replacement in the network namespace from the repository root.

```bash
sudo .venv/bin/python - <<'PY'
import json
import subprocess
from nest.topology import Node, connect

left, right = Node("h1"), Node("h2")
sender, _ = connect(left, right)
sender.set_qdisc("fq_codel")
sender.set_qdisc("fq_pie")
queues = json.loads(subprocess.check_output(
    ["tc", "-n", left.id, "-j", "qdisc", "show", "dev", sender.ifb_id]
))
assert [q["kind"] for q in queues if q.get("parent") == "1:1"] == ["fq_pie"], queues
print("Kernel installed FQ-PIE on the sending IFB.")
PY
```

## Troubleshoot Linux prerequisites

- If NeST reports a network namespace permission error, run `sudo unshare --net true`. If it fails, use a Linux host or VM that allows network namespace creation.
- If Linux cannot create the IFB device, run `sudo modprobe ifb` and repeat the tests. If the module is unavailable, use a kernel that provides IFB.
- If a test fails, rerun the same command with `-vv` in place of `-q`. Record the failing test name, Python version, and `uname -r` output.
