# How does gVisor isolate containers, and how does its approach differ from a hypervisor?

_Researched 2026-12-13 12:09 UTC by sandbox `notebook-demo-a-1797163765`._

## Key findings
*   gVisor is an open-source container sandbox that provides virtualization-like isolation with resource efficiency [1].
*   It intercepts application system calls and implements a large portion of the Linux system call Application Binary Interface (ABI) in userspace [1].
*   The core component, the Sentry, is a userspace kernel written in Go, which handles system calls, process management, signal handling, and networking [1].
*   gVisor enhances security by running the Sentry under a restrictive seccomp filter and in isolated user and mount namespaces, acting as a second layer of defense [1].
*   Its memory-safe Go implementation aims to prevent common pitfalls found in C-based software [1].
*   gVisor adds overhead to system-call-intensive and I/O-intensive workloads, but has little effect on CPU-bound workloads [1].
*   It differs from a hypervisor by virtualizing the OS API (system calls) in userspace, rather than virtualizing hardware to run entire guest operating systems [1].

## How it works
gVisor isolates containers by acting as an application kernel that intercepts and handles system calls and page faults from the sandboxed workload instead of passing them to the host Linux kernel [1]. Its core component, the Sentry, is a userspace kernel written in Go that implements a large subset of the Linux system-call interface [1]. This logic runs entirely within gVisor's memory-safe code [1].

To achieve system call interception, gVisor uses a "platform" interface [1]. Two platforms are currently provided:
*   **Systrap**: Uses the `seccomp-bpf` subsystem's `SECCOMP_RET_TRAP` feature, where a sandboxed system call triggers a `SIGSYS` signal, handing control to gVisor [1]. This method requires no hardware virtualization and works inside virtual machines [1].
*   **KVM**: Uses the kernel's KVM functionality, allowing the Sentry to act as both a guest kernel and a virtual machine monitor [1]. This performs best on bare-metal hosts [1].

Further isolation is provided by running the Sentry under a restrictive `seccomp` filter and in isolated user and mount namespaces [1].

## Open questions
*   How does gVisor's performance overhead, especially for I/O and system-call-intensive workloads, compare quantitatively to traditional hardware-virtualized environments (VMs) or a full hypervisor?
*   While gVisor uses KVM functionality and allows the Sentry to act as a virtual machine monitor, what are the precise architectural differences between gVisor's KVM platform and a traditional bare-metal hypervisor that virtualizes hardware?
*   The source states gVisor does not protect against hardware side-channel attacks like Spectre; how do these compare to the protections offered by traditional hypervisors?

## Sources

1. [GVisor](https://en.wikipedia.org/wiki/GVisor)
