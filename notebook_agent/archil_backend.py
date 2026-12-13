"""Archil wiring: one persistent disk + disposable sandboxes.

The disk is the agent's long-term workspace. Sandboxes are temporary
hands: each one mounts the same disk at ``/mnt/notebook``, does its work,
and can be paused or thrown away without losing a single note.
"""

from __future__ import annotations

import os

MOUNT_PATH = "/mnt/notebook"


def _archil():
    import archil  # official SDK: pip install archil

    api_key = os.environ.get("ARCHIL_API_KEY", "")
    if not api_key:
        raise RuntimeError("ARCHIL_API_KEY is not set")
    archil.configure(
        api_key=api_key,
        region=os.environ.get("ARCHIL_REGION", "aws-us-west-2"),
    )
    return archil


def ensure_disk(name: str):
    """Return the named disk, creating it on first use."""
    archil = _archil()
    for disk in archil.list_disks(name=name):
        if disk.name == name:
            return disk, False
    result = archil.create_disk(name=name)
    disk = result.disk.wait_until_ready()
    return disk, True


def create_sandbox(name: str, disk):
    """Fresh 1 vCPU / 2 GiB sandbox with the notebook disk mounted."""
    archil = _archil()
    return archil.create_sandbox(
        name=name,
        vcpu_count=1,
        mem_size_mib=2048,
        max_ttl_seconds=3600,
        idle_ttl_seconds=600,
        mounts=[archil.SandboxMountSpec(disk=disk, path=MOUNT_PATH)],
        labels={"app": "archil-research-notebook"},
    )


def exec_fn_for(sandbox):
    def run(command: str) -> str:
        result = sandbox.exec(command, timeout_seconds=120)
        if result.exit_code:
            raise RuntimeError(
                f"sandbox command failed ({result.exit_code}): "
                f"{result.stderr.strip()[:500]}"
            )
        return result.stdout

    return run
