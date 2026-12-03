# SPDX-License-Identifier: GPL-2.0-only
# Copyright (c) 2019-2020 NITK Surathkal

"""Util functions"""

import importlib
import subprocess

from .exec import exec_subprocess


def is_dependency_installed(tool):
    """
    util to check if a tool is installed

    Parameters
    ----------
    tool : str
        tool to check

    Returns
    -------
    bool
        true if the `tool` is installed

    """
    return_code = exec_subprocess(f"type {tool}", shell=True)
    return return_code == 0


def is_package_installed(package):
    """
    Utility function to check if a python package is installed.
    This is done using importlib.

    Parameters
    ----------
    package : str
        package name to check for

    Returns
    -------
    bool
        true if the `package` is installed
    """
    is_pkg_present = False

    # Use importlib to find if the package exists
    spec = importlib.util.find_spec(package)

    # If package exists, return True
    if spec is not None:
        is_pkg_present = True

    return is_pkg_present


def is_port_free(ns_name: str, port: int, protocol: str | None = None) -> bool:
    """Check whether a local listening port is available in a namespace.

    Parameters
    ----------
    ns_name : str
        Name of the network namespace to inspect.
    port : int
        Local port number to check.
    protocol : str, optional
        Inspect TCP or UDP. By default both protocols are checked.

    Returns
    -------
    bool
        True if there is no listening socket for the selected transport.
    """
    protocols = {None: "-tu", "tcp": "-t", "udp": "-u"}
    if protocol not in protocols:
        raise ValueError("protocol must be tcp or udp")
    command = [
        "ip",
        "netns",
        "exec",
        ns_name,
        "ss",
        "-Hln",
        protocols[protocol],
        f"sport = :{port}",
    ]
    return not subprocess.check_output(command, text=True).strip()
