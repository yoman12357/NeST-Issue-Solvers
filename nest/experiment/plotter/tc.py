# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2019-2025 NITK Surathkal

"""Plot tc results"""

import logging
import math
import matplotlib.pyplot as plt
import pandas as pd
from nest import config
from .common import simple_plot, simple_gnu_plot
from ..pack import Pack

logger = logging.getLogger(__name__)


def _extract_from_tc_stats(stats, node, interface):
    """
    Extract information from tc stats and convert it to
    conveniently plottable data format

    Parameters
    ----------
    stats : List
        List of timestamps and stats
    node : str
        Node from which tc results were obtained from
    interface : str
        Interface from which results were obtained from
    """
    if len(stats) == 0:
        logger.warning(
            "Qdisc at %s of %s doesn't have any parsed tc result.", interface, node
        )
        return None

    qdisc = stats[0]["kind"]
    start_time = float(stats[0]["timestamp"])

    metric_names = dict.fromkeys(
        param
        for sample in stats
        for param in sample
        if param not in ("timestamp", "kind")
    )
    stats_params = {
        param: [sample.get(param, math.nan) for sample in stats]
        for param in metric_names
    }
    timestamp = [float(sample["timestamp"]) - start_time for sample in stats]

    return (qdisc, timestamp, stats_params)


def _plot_tc_stats(stats, node, interface):
    """
    Plot tc stats of the flow

    Parameters
    ----------
    exp_name : str
        Name of experiment for which results were obtained
    stats : List
        List with timestamps and stats
    node : str
        Node from which tc results were obtained from
    interface : str
        Interface from which results were obtained from
    """
    values = _extract_from_tc_stats(stats, node, interface)
    if values is None:
        return
    qdisc, timestamp, stats_params = values

    for param in stats_params:
        base_filename = f"{node}_{interface}_{qdisc}_{param}"
        legend_string = f"Interface {interface} in {node}"

        # Always generate data files
        data_frame = pd.DataFrame(list(zip(timestamp, stats_params[param])))
        Pack.dump_datfile("tc", f"{base_filename}.dat", data_frame)
        observations = data_frame[1].count()
        if observations == 0:
            continue
        sparse = observations < len(timestamp) or observations == 1

        # Generate plot using matplotlib
        if config.get_value("enable_matplot"):
            fig = simple_plot(
                "Traffic Control (tc) Statistics",
                timestamp,
                stats_params[param],
                ["Time (Seconds)", param],
                legend_string=legend_string,
                marker="o" if sparse else None,
            )
            Pack.dump_plot("tc", f"{base_filename}.png", fig)
            plt.close(fig)

        # Generate plot using gnuplot
        if config.get_value("enable_gnuplot"):
            # Store paths in a dict for .dat, .eps and .plt
            paths = {
                "dat": Pack.get_path("tc", f"{base_filename}.dat"),
                "eps": Pack.get_path("tc", f"{base_filename}.eps"),
                "plt": Pack.get_path("tc", f"{base_filename}.plt"),
            }

            simple_gnu_plot(
                paths,
                ["Time (Seconds)", param],
                legend_string,
                "Traffic Control (tc) Statistics",
                smooth=not sparse and observations >= 3,
            )


def plot_tc(parsed_data):
    """
    Plot statistics obtained from tc

    Parameters
    ----------
    exp_name : str
        Name of experiment for which results were obtained
    parsed_data : Dict
        JSON data parsed from ss
    """
    for node in parsed_data:
        node_data = parsed_data[node]
        for interfaces in node_data:
            for interface in interfaces:
                qdisc = interfaces[interface]
                for handle in qdisc:
                    stats = qdisc[handle]
                    _plot_tc_stats(stats, node, interface)
