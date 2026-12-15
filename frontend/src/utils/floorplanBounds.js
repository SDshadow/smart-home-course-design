const SCALE = 100;

/**
 * Bounding box of the whole home in metres. Walls and furniture both
 * contribute so the perspective camera never clips the model.
 */
export function floorplanBounds(objects) {
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;

  for (const obj of objects || []) {
    if (obj.type === 'wall') {
      for (const point of [obj.start, obj.end]) {
        if (!Array.isArray(point)) continue;
        minX = Math.min(minX, point[0]);
        minY = Math.min(minY, point[1]);
        maxX = Math.max(maxX, point[0]);
        maxY = Math.max(maxY, point[1]);
      }
      continue;
    }
    const x = Number(obj.x) || 0;
    const y = Number(obj.y) || 0;
    const w = Number(obj.width) || 100;
    const h = Number(obj.height) || 100;
    minX = Math.min(minX, x - w / 2);
    minY = Math.min(minY, y - h / 2);
    maxX = Math.max(maxX, x + w / 2);
    maxY = Math.max(maxY, y + h / 2);
  }

  if (!Number.isFinite(minX) || !Number.isFinite(minY)) {
    minX = 0;
    minY = 0;
    maxX = 1500;
    maxY = 1050;
  }

  const pad = 60;
  minX -= pad;
  minY -= pad;
  maxX += pad;
  maxY += pad;

  return {
    minX,
    minY,
    maxX,
    maxY,
    w: maxX - minX,
    d: maxY - minY,
    wm: (maxX - minX) / SCALE,
    dm: (maxY - minY) / SCALE,
    cx: (minX + maxX) / 2 / SCALE,
    cz: (minY + maxY) / 2 / SCALE,
  };
}
