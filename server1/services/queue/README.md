# server1/services/queue

<!-- generated: file list of this folder -->

[← up](../README.md)

The queue in front of llama-swap: one heavy job at a time
([how it works](../../architecture.md#one-heavy-job-at-a-time)).

| Name | Content |
| --- | --- |
| [coda.py](coda.py) | Proxy on the port of llama-swap that lets one heavy job through at a time, in order of arrival (system service coda-ai.service) |
