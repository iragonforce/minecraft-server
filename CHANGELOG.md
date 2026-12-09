# Server updates

## 2026-12-09

- Updated Bedrock Dedicated Server from `1.26.66.1` to `1.26.70.3`, game release `1.26.70` and network protocol `2259`. Verified service health and LAN discovery. [Deployment record](https://github.com/iragonforce/ops/blob/3851fd9/docs/changes/2026-12-09-nexus-bedrock-26-70.md)
- Confirmed that a `1.26.70` LAN client repeatedly sent discovery packets of type `3`. NetherNetProxy `v0.1.0-rc2` handles types `0`, `1`, and `2`, so the proxy never reached its Bedrock handshake. The client reported `InitialConnection-100`, Mojang's unicast signaling delivery failure. The iPhone reported the same code when connecting by address. That direct path still needs separate verification. [Mojang protocol reference](https://mojang.github.io/bedrock-protocol-docs/1.26.70/types/disconnect-fail-reason/)
- A temporary relay on UDP 7551 forwarded LAN discovery and signaling to Bedrock's native responder. The owner confirmed an Xbox entered the world, and Bedrock logged multiple successful spawns during the trials. The relay used a separate backend UDP socket for each LAN client. The Bedrock container stayed up throughout.
- The temporary relay was stopped at the owner's request, and the original NetherNetProxy service resumed. No permanent relay was deployed. At the subsequent check the owner reported gameplay working and Bedrock showed one player online. Existing gameplay continued after the original proxy resumed. A fresh `1.26.70` Xbox join through the original proxy remains unverified.
