# server1/config/systemd

<!-- generated: file list of this folder -->

[← up](../README.md)

systemd units of the services on the host.

| Name | Content |
| --- | --- |
| [ace-server.service](ace-server.service) | systemd unit of ace-server (songs) |
| [coda-ai.service](coda-ai.service) | systemd unit of the queue in front of llama-swap (port 8080) |
| [llama-swap.service](llama-swap.service) | systemd unit of llama-swap (127.0.0.1:8081, behind the queue) |
| [stato-ai.service](stato-ai.service) | systemd user unit of the status service (memory, CPU and loaded models for the status bar) |
| [trascrizione.service](trascrizione.service) | systemd unit of the transcription service (dictation) |
| [voci.service](voci.service) | systemd unit of the voice service |
