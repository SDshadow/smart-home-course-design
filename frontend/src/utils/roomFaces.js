const SCALE = 100;
const EPS = 1;

function round(value) {
  return Math.round(value * 100) / 100;
}

function floorKindForName(name) {
  if (!name) return { kind: 'wood', label: '木地板' };
  if (name.includes('客厅') || name.includes('餐厅') || name.includes('大厅')) {
    return { kind: 'stoneWood', label: '石木地板' };
  }
  if (name.includes('卧')) return { kind: 'bedroomWood', label: '木地板' };
  if (['厨房', '卫生间', '主卫', '公卫', '阳台'].some((part) => name.includes(part))) {
    return { kind: 'stone', label: '石材地面' };
  }
  return { kind: 'wood', label: '木地板' };
}

/**
 * Find every closed wall space with a flood fill over the orthogonal wall grid.
 * Each returned annotation carries the room ids inside the space, its footprint
 * cells and the floor material the renderer should use.
 */
export function buildRoomFaces(objects, roomNames) {
  const walls = (objects || []).filter((obj) => obj.type === 'wall');
  if (!walls.length) return [];

  const xsSet = new Set();
  const ysSet = new Set();
  const verticalWalls = [];
  const horizontalWalls = [];
  let diagonal = false;

  for (const wall of walls) {
    const [x1, y1] = wall.start || [];
    const [x2, y2] = wall.end || [];
    if (![x1, y1, x2, y2].every(Number.isFinite)) continue;
    xsSet.add(round(x1));
    xsSet.add(round(x2));
    ysSet.add(round(y1));
    ysSet.add(round(y2));
    if (Math.abs(x1 - x2) < EPS) {
      verticalWalls.push({
        x: round((x1 + x2) / 2),
        y1: Math.min(y1, y2),
        y2: Math.max(y1, y2),
      });
    } else if (Math.abs(y1 - y2) < EPS) {
      horizontalWalls.push({
        y: round((y1 + y2) / 2),
        x1: Math.min(x1, x2),
        x2: Math.max(x1, x2),
      });
    } else {
      diagonal = true;
    }
  }

  if (diagonal) return [];

  const xs = [...xsSet].sort((a, b) => a - b);
  const ys = [...ysSet].sort((a, b) => a - b);
  if (xs.length < 2 || ys.length < 2) return [];

  const cells = [];
  for (let i = 0; i < xs.length - 1; i += 1) {
    for (let j = 0; j < ys.length - 1; j += 1) {
      const x1 = xs[i];
      const x2 = xs[i + 1];
      const y1 = ys[j];
      const y2 = ys[j + 1];
      if (x2 - x1 < EPS || y2 - y1 < EPS) continue;
      cells.push({ i, j, x1, x2, y1, y2, key: `${i}-${j}` });
    }
  }
  if (!cells.length) return [];

  const byKey = new Map(cells.map((cell) => [cell.key, cell]));

  const blocked = (a, b) => {
    if (a.i === b.i && Math.abs(a.j - b.j) === 1) {
      const sharedY = a.j < b.j ? a.y2 : a.y1;
      return horizontalWalls.some(
        (wall) =>
          Math.abs(wall.y - sharedY) < EPS &&
          wall.x1 <= a.x1 + EPS &&
          wall.x2 >= a.x2 - EPS,
      );
    }
    if (a.j === b.j && Math.abs(a.i - b.i) === 1) {
      const sharedX = a.i < b.i ? a.x2 : a.x1;
      return verticalWalls.some(
        (wall) =>
          Math.abs(wall.x - sharedX) < EPS &&
          wall.y1 <= a.y1 + EPS &&
          wall.y2 >= a.y2 - EPS,
      );
    }
    return true;
  };

  const visited = new Set();
  const components = [];
  for (const cell of cells) {
    if (visited.has(cell.key)) continue;
    const stack = [cell];
    const component = [];
    visited.add(cell.key);
    while (stack.length) {
      const current = stack.pop();
      component.push(current);
      for (const [di, dj] of [
        [-1, 0],
        [1, 0],
        [0, -1],
        [0, 1],
      ]) {
        const neighbor = byKey.get(`${current.i + di}-${current.j + dj}`);
        if (!neighbor || visited.has(neighbor.key) || blocked(current, neighbor)) {
          continue;
        }
        visited.add(neighbor.key);
        stack.push(neighbor);
      }
    }
    components.push(component);
  }

  const points = [];
  for (const obj of objects || []) {
    if (obj.type !== 'furniture' || !obj.roomId || obj.subType === 'curtain') continue;
    points.push({
      x: Number(obj.x) || 0,
      y: Number(obj.y) || 0,
      roomId: obj.roomId,
    });
  }
  if (!points.length) return [];

  const cellAt = (x, y) => {
    for (const cell of cells) {
      if (x >= cell.x1 - EPS && x <= cell.x2 + EPS && y >= cell.y1 - EPS && y <= cell.y2 + EPS) {
        return cell;
      }
    }
    return null;
  };

  const pointsByCell = new Map();
  for (const point of points) {
    const cell = cellAt(point.x, point.y);
    if (!cell) continue;
    if (!pointsByCell.has(cell.key)) pointsByCell.set(cell.key, new Map());
    const counts = pointsByCell.get(cell.key);
    counts.set(point.roomId, (counts.get(point.roomId) || 0) + 1);
  }

  const faces = [];
  for (const component of components) {
    const roomCounts = new Map();
    for (const cell of component) {
      const counts = pointsByCell.get(cell.key);
      if (!counts) continue;
      for (const [roomId, count] of counts) {
        roomCounts.set(roomId, (roomCounts.get(roomId) || 0) + count);
      }
    }
    if (!roomCounts.size) continue;

    const roomIds = [...roomCounts.keys()];
    const [dominantRoomId] = [...roomCounts.entries()].sort((a, b) => b[1] - a[1])[0];
    const roomName = roomNames[dominantRoomId] || '房间';
    const floor = floorKindForName(roomName);
    const footprint = component.map((cell) => ({
      x1: cell.x1,
      x2: cell.x2,
      y1: cell.y1,
      y2: cell.y2,
      w: cell.x2 - cell.x1,
      h: cell.y2 - cell.y1,
    }));
    const area = footprint.reduce((sum, cell) => sum + (cell.w * cell.h) / (SCALE * SCALE), 0);
    const bbox = footprint.reduce(
      (box, cell) => ({
        minX: Math.min(box.minX, cell.x1),
        minY: Math.min(box.minY, cell.y1),
        maxX: Math.max(box.maxX, cell.x2),
        maxY: Math.max(box.maxY, cell.y2),
      }),
      { minX: Infinity, minY: Infinity, maxX: -Infinity, maxY: -Infinity },
    );

    faces.push({
      id: `face-${faces.length}`,
      roomId: dominantRoomId,
      roomIds,
      roomName,
      floorKind: floor.kind,
      floorLabel: floor.label,
      cells: footprint,
      area: round(area),
      bbox,
    });
  }

  return faces.sort((a, b) => b.area - a.area);
}
