# Q: Based on your earlier notes, what trade-off does gVisor make compared with running containers directly on the host kernel?

_Answered 2026-12-13 12:10 UTC by sandbox `notebook-demo-b-1797163782` from earlier notes._

gVisor introduces performance overhead, particularly for system-call-intensive and I/O-intensive workloads, when compared to running containers directly on the host kernel. However, it has little effect on CPU-bound workloads (notes/20261213-120940-how-does-gvisor-isolate-containers-and-how-does.md). This trade-off is made to achieve enhanced security and isolation by intercepting and handling application system calls in userspace (notes/20261213-120940-how-does-gvisor-isolate-containers-and-how-does.md).

## Notes consulted

- notes/20261213-120940-how-does-gvisor-isolate-containers-and-how-does.md
