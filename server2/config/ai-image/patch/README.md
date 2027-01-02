# server2/config/ai-image/patch

<!-- generated: file list of this folder -->

[← up](../README.md)

Patches applied by the Dockerfile.

| Name | Content |
| --- | --- |
| [llamacpp-pr33456-096cffb6-b13361.patch](llamacpp-pr33456-096cffb6-b13361.patch) | llama.cpp pull request 33456 rebased on b13361, `tools/mtmd` part: projector of Unlimited-SVG as one 2048×2048 view |
| [acestep-dreamvae-threads.patch](acestep-dreamvae-threads.patch) | acestep.cpp: the DreamVAE decoder and the number of threads from `ACE_THREADS`, the same patch as server1 |
| [janas-v2026.12.28-picture-cache.patch](janas-v2026.12.28-picture-cache.patch) | Janas: the encoded pictures stay in memory (64 MB, `JANAS_IMAGE_CACHE_MB`; 0 = off), the same patch as server1 |
| [janas-v2026.12.28-container-memory.patch](janas-v2026.12.28-container-memory.patch) | Janas: in a container (cgroup v2) the free memory counts the whole file cache, active and inactive, as `MemAvailable` does on a host ([why](../../../tests/README.md#janas-in-a-container)) |
