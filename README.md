# Serega Craft Minecraft server

Bedrock server versions, LAN compatibility notes and update history for Serega Craft. See the [changelog](CHANGELOG.md) for the currently deployed version and verification status.

The Nexus Bedrock service uses the [Ops Compose definition](https://github.com/iragonforce/ops/blob/consolidate/hosts/nexus/files/srv/containers/compose/minecraft-bedrock/compose.yaml). The Xbox discovers Serega Craft through [NetherNetProxy](https://github.com/FlowLabsWorks/NetherNetProxy), which advertises the world on the LAN and transfers the console to the dedicated server. A LAN advertisement only verifies discovery. Verify a real join after updating either component.

World data, backups and credentials are stored outside this repository.
