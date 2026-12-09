# Server updates

## 2026-12-09

- Updated Bedrock Dedicated Server from `1.26.66.1` to `1.26.70.3`, game release `1.26.70` and network protocol `2259`. Verified service health and LAN discovery. Xbox and iPhone joins are being investigated. [Deployment record](https://github.com/iragonforce/ops/blob/3851fd9/docs/changes/2026-12-09-nexus-bedrock-26-70.md)
- Confirmed a LAN signaling compatibility failure. A client retry sent authenticated discovery packet type `3` repeatedly. The installed NetherNetProxy `v0.1.0-rc2` dispatches types `0`, `1`, and `2`, so the attempt ended before the proxy reached the Bedrock handshake. The client reported `InitialConnection-100`, which Mojang identifies as a NetherNet unicast signaling delivery failure. The iPhone also reported the error when joining by direct address, so direct connectivity needs separate verification. [Mojang protocol reference](https://mojang.github.io/bedrock-protocol-docs/1.26.70/types/disconnect-fail-reason/)
