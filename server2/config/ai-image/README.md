# server2/config/ai-image

<!-- generated: file list of this folder -->

[← up](../README.md)

Image of the `ai` container: every engine built for this CPU, run by supervisord.

| Name | Content |
| --- | --- |
| [patch/](patch/README.md) | Patches applied by the Dockerfile: an upstream pull request of llama.cpp, two local ones for Janas |
| [Dockerfile](Dockerfile) | image definition |
| [supervisord.conf](supervisord.conf) | supervisord programs of the `ai` container: queue, llama-swap, ace-server, voice service, dictation service |
