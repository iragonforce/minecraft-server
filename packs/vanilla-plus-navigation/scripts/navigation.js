// Passive coordinate helpers. No commands, inventory changes or teleportation.
const labels = {
  "minecraft:overworld": "Overworld",
  "minecraft:nether": "Nether",
  "minecraft:the_end": "End",
};

export function recordLocation(dimension, location) {
  if (typeof dimension !== "string" || !location ||
      ![location.x, location.y, location.z].every(Number.isFinite)) return null;
  return { dimension, x: Math.floor(location.x), y: Math.floor(location.y), z: Math.floor(location.z) };
}

export function counterpart(dimension, location) {
  if (!location || ![location.x, location.z].every(Number.isFinite)) return null;
  const ratio = dimension === "minecraft:overworld" ? 1/8 : dimension === "minecraft:nether" ? 8 : null;
  if (ratio === null) return null;
  return { dimension: ratio === 8 ? "minecraft:overworld" : "minecraft:nether",
    x: Math.floor(location.x * ratio), z: Math.floor(location.z * ratio) };
}

function describeHorizontal(point) {
  return `${labels[point.dimension] || point.dimension}: X ${point.x}, Z ${point.z}`;
}

export function deathMessage(point) {
  const text = `[Vanilla+] Last death — ${describeHorizontal(point)}, Y ${point.y}.`;
  const equivalent = counterpart(point.dimension, point);
  return equivalent ? `${text} Approximate counterpart — ${describeHorizontal(equivalent)}.` : text;
}

export function portalMessage(fromDimension, fromLocation, toDimension) {
  const equivalent = counterpart(fromDimension, fromLocation);
  if (!equivalent || equivalent.dimension !== toDimension) return null;
  return `[Vanilla+] Coordinate conversion — ${describeHorizontal(equivalent)} (approximate; portal placement can differ).`;
}

export function installNavigation(world, report = () => {}) {
  // World properties survive save/restart; each player has a private pending
  // death record, cleared only after a successful message on spawn.
  const key = id => `vanilla_plus:death_${id}`;
  const safely = handler => event => {
    try { handler(event); } catch (_) { report("navigation event failed"); }
  };
  world.afterEvents.entityDie.subscribe(safely(({deadEntity}) => {
    if (deadEntity.typeId !== "minecraft:player") return;
    const point = recordLocation(deadEntity.dimension.id, deadEntity.location);
    if (point) world.setDynamicProperty(key(deadEntity.id), JSON.stringify(point));
  }));
  world.afterEvents.playerSpawn.subscribe(safely(({player}) => {
    const property = key(player.id);
    const raw = world.getDynamicProperty(property);
    if (typeof raw !== "string") return;
    const point = JSON.parse(raw);
    if (!recordLocation(point.dimension, point)) return;
    player.sendMessage(deathMessage(point));
    world.setDynamicProperty(property, undefined);
  }));
  world.afterEvents.playerDimensionChange.subscribe(safely(event => {
    const message = portalMessage(event.fromDimension.id, event.fromLocation, event.toDimension.id);
    if (message) event.player.sendMessage(message);
  }));
}
