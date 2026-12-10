import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { ContactShadows, Edges, Html } from '@react-three/drei';
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

import { useDeviceStore } from '../../store/useDeviceStore';
import {
  bedroomWoodFloorMaps,
  stoneFloorMaps,
  stoneWoodFloorMaps,
  woodFloorMaps,
} from '../../utils/proceduralTextures';
import FurnitureModel3D from '../canvas/FurnitureModels3D';
import SceneEffects from '../canvas/SceneEffects';
import SceneEnvironment from '../canvas/SceneEnvironment';
import { getObjectBounds3D } from '../canvas/furnitureBounds3D';
import DeviceEffect3D from '../devices/DeviceEffect3D';

const SCALE = 100;
const WALL_HEIGHT = 2.7;

// The camera sits directly above the home centre. The compass buttons only
// rotate the map around the vertical axis by changing the camera's up vector.
const UP_DIRECTIONS = {
  north: [0, 0, 1],
  south: [0, 0, -1],
  east: [-1, 0, 0],
  west: [1, 0, 0],
};

/**
 * Bounding box of the whole home in metres. Walls and furniture both
 * contribute so the perspective camera never clips the model.
 */
function floorplanBounds(objects) {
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

/* eslint-disable react-hooks/immutability -- perspective camera state is imperative three.js state */
function CameraRig({ bounds, view }) {
  const { camera, size, invalidate } = useThree();

  useEffect(() => {
    const aspect = Math.max(0.5, size.width / Math.max(1, size.height));
    const viewWidth = Math.max(bounds.wm, bounds.dm * aspect) * 1.08;
    const viewHeight = viewWidth / aspect;
    const [ux, uy, uz] = UP_DIRECTIONS[view] || UP_DIRECTIONS.south;

    camera.left = -viewWidth / 2;
    camera.right = viewWidth / 2;
    camera.top = viewHeight / 2;
    camera.bottom = -viewHeight / 2;
    camera.position.set(bounds.cx, 40, bounds.cz);
    camera.up.set(ux, uy, uz);
    camera.lookAt(bounds.cx, 0, bounds.cz);
    camera.near = 0.1;
    camera.far = 200;
    camera.zoom = 1;
    camera.updateProjectionMatrix();
    invalidate();
  }, [bounds, camera, invalidate, size, view]);

  return null;
}
/* eslint-enable react-hooks/immutability */

/* eslint-disable react-hooks/immutability -- shadow-map flags are imperative three.js state */
function StaticShadows({ objects }) {
  const { gl } = useThree();

  useEffect(() => {
    gl.shadowMap.autoUpdate = false;
    gl.shadowMap.needsUpdate = true;
  }, [gl]);

  useEffect(() => {
    gl.shadowMap.needsUpdate = true;
  }, [gl, objects]);

  return null;
}
/* eslint-enable react-hooks/immutability */

function DeviceInvalidator() {
  const invalidate = useThree((state) => state.invalidate);

  useEffect(() => useDeviceStore.subscribe(() => invalidate()), [invalidate]);

  return null;
}

/**
 * Opt-in profiling hook for the benchmark script. It is only mounted when the
 * page is opened with ?perf=1, so normal usage pays no cost.
 */
/* eslint-disable react-hooks/immutability -- benchmark probe writes renderer metrics and timing refs */
function PerfProbe() {
  const gl = useThree((state) => state.gl);
  const scene = useThree((state) => state.scene);
  const samples = useRef([]);
  const last = useRef(0);
  const lastRender = useRef({ calls: 0, triangles: 0 });

  useEffect(() => {
    gl.info.autoReset = false;
    window.__view3dPerf = {
      reset: () => {
        samples.current = [];
        last.current = performance.now();
      },
      snapshot: () => {
        const list = [...samples.current].sort((a, b) => a - b);
        const total = list.reduce((sum, value) => sum + value, 0);
        const avg = list.length ? total / list.length : 0;
        const p95 = list.length
          ? list[Math.min(list.length - 1, Math.floor(list.length * 0.95))]
          : 0;
        let pointLights = 0;
        let meshes = 0;
        scene.traverse((obj) => {
          if (obj.isPointLight) pointLights += 1;
          if (obj.isMesh) meshes += 1;
        });
        return {
          frames: list.length,
          avgFrameMs: Number(avg.toFixed(2)),
          fps: avg ? Number((1000 / avg).toFixed(1)) : 0,
          p95FrameMs: Number(p95.toFixed(2)),
          calls: lastRender.current.calls,
          triangles: lastRender.current.triangles,
          geometries: gl.info.memory.geometries,
          textures: gl.info.memory.textures,
          programs: gl.info.programs?.length ?? 0,
          pointLights,
          meshes,
          dpr: gl.getPixelRatio(),
          size: [gl.domElement.width, gl.domElement.height],
        };
      },
    };
    return () => {
      gl.info.autoReset = true;
      delete window.__view3dPerf;
    };
  }, [gl, scene]);

  useFrame(() => {
    lastRender.current = {
      calls: gl.info.render.calls,
      triangles: gl.info.render.triangles,
    };
    gl.info.reset();
    const now = performance.now();
    const delta = now - last.current;
    last.current = now;
    if (delta > 0 && delta < 1000) {
      samples.current.push(delta);
      if (samples.current.length > 900) samples.current.shift();
    }
  });

  return null;
}
/* eslint-enable react-hooks/immutability */

function Walls25D({ walls }) {
  const merged = useMemo(() => {
    const bodies = [];
    const plinths = [];
    for (const obj of walls) {
      const [x1, y1] = obj.start;
      const [x2, y2] = obj.end;
      const length = Math.hypot(x2 - x1, y2 - y1) / SCALE;
      const angle = -Math.atan2(y2 - y1, x2 - x1);
      const midX = (x1 + x2) / 2 / SCALE;
      const midZ = (y1 + y2) / 2 / SCALE;
      const thickness = Math.max(0.1, (obj.depth || 15) / SCALE);

      const body = new THREE.BoxGeometry(length, WALL_HEIGHT, thickness);
      body.rotateY(angle);
      body.translate(midX, WALL_HEIGHT / 2, midZ);
      bodies.push(body);

      const plinth = new THREE.BoxGeometry(length + 0.03, 0.08, thickness + 0.04);
      plinth.rotateY(angle);
      plinth.translate(midX, 0.04, midZ);
      plinths.push(plinth);
    }
    const output = {
      bodies: bodies.length ? mergeGeometries(bodies, false) : null,
      plinths: plinths.length ? mergeGeometries(plinths, false) : null,
    };
    bodies.forEach((geometry) => geometry.dispose());
    plinths.forEach((geometry) => geometry.dispose());
    return output;
  }, [walls]);

  useEffect(
    () => () => {
      merged.bodies?.dispose();
      merged.plinths?.dispose();
    },
    [merged],
  );

  return (
    <>
      {merged.bodies && (
        <mesh geometry={merged.bodies} castShadow receiveShadow>
          <meshStandardMaterial
            color="#c9c9c9"
            roughness={0.92}
            metalness={0.02}
            side={THREE.DoubleSide}
          />
        </mesh>
      )}
      {merged.plinths && (
        <mesh geometry={merged.plinths} receiveShadow>
          <meshStandardMaterial color="#8a8a8a" roughness={0.55} metalness={0.02} />
        </mesh>
      )}
    </>
  );
}

function SceneItem({ obj, selected, onSelect }) {
  const device = useDeviceStore((state) => state.byObjectId[obj.id]);
  const x = (Number(obj.x) || 0) / SCALE;
  const z = (Number(obj.y) || 0) / SCALE;
  const bounds = getObjectBounds3D(obj);
  const width = (Number(obj.width) || 100) / SCALE;
  const depth = (Number(obj.height) || 100) / SCALE;

  return (
    <group
      position={[x, 0, z]}
      rotation={[0, -((Number(obj.rotation) || 0) * Math.PI) / 180, 0]}
      onClick={
        device
          ? (event) => {
              event.stopPropagation();
              onSelect(obj.id, { x: event.nativeEvent.clientX, y: event.nativeEvent.clientY });
            }
          : undefined
      }
      onPointerOver={
        device
          ? (event) => {
              event.stopPropagation();
              document.body.style.cursor = 'pointer';
            }
          : undefined
      }
      onPointerOut={device ? () => { document.body.style.cursor = ''; } : undefined}
    >
      <FurnitureModel3D obj={obj} />
      <DeviceEffect3D obj={obj} />

      {device && (
        <mesh position={[0, Math.min(1.2, bounds.y + 0.4), 0]}>
          <boxGeometry args={[Math.max(width, 0.45), 1.4, Math.max(depth, 0.45)]} />
          <meshBasicMaterial transparent opacity={0} depthWrite={false} />
        </mesh>
      )}

      {selected && (
        <mesh position={[0, 0.035, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <ringGeometry args={[Math.max(width, depth) * 0.48, Math.max(width, depth) * 0.56, 40]} />
          <meshBasicMaterial color="#f5f5f5" transparent opacity={0.8} side={THREE.DoubleSide} />
        </mesh>
      )}
    </group>
  );
}

/**
 * Approximate each room's footprint from the furniture assigned to it.
 * Curtains sit on walls and would stretch the box across neighbouring rooms,
 * so they are skipped. The result drives the size of the light pool.
 */
function roomRegions(objects) {
  const boxes = new Map();

  for (const obj of objects || []) {
    if (obj.type !== 'furniture' || !obj.roomId || obj.subType === 'curtain') continue;
    const x = Number(obj.x) || 0;
    const y = Number(obj.y) || 0;
    const w = Number(obj.width) || 0;
    const h = Number(obj.height) || 0;
    const rot = ((Number(obj.rotation) || 0) * Math.PI) / 180;
    const ex = Math.abs(w * Math.cos(rot)) + Math.abs(h * Math.sin(rot));
    const ey = Math.abs(w * Math.sin(rot)) + Math.abs(h * Math.cos(rot));
    const box = boxes.get(obj.roomId) || {
      minX: Infinity,
      minY: Infinity,
      maxX: -Infinity,
      maxY: -Infinity,
    };
    box.minX = Math.min(box.minX, x - ex / 2);
    box.minY = Math.min(box.minY, y - ey / 2);
    box.maxX = Math.max(box.maxX, x + ex / 2);
    box.maxY = Math.max(box.maxY, y + ey / 2);
    boxes.set(obj.roomId, box);
  }

  const regions = new Map();
  for (const [roomId, box] of boxes) {
    const w = (box.maxX - box.minX) / SCALE;
    const d = (box.maxY - box.minY) / SCALE;
    regions.set(roomId, {
      cx: (box.minX + box.maxX) / 2 / SCALE,
      cz: (box.minY + box.maxY) / 2 / SCALE,
      radius: Math.max(1.7, Math.min(5.6, Math.max(w, d) * 0.64)),
    });
  }
  return regions;
}

const FLOOR_TILE = { stoneWood: 1.6, bedroomWood: 1.4, wood: 1.4, stone: 1.2 };

function floorKind(name) {
  if (!name) return 'wood';
  if (name.includes('客厅') || name.includes('餐厅') || name.includes('大厅')) {
    return 'stoneWood';
  }
  if (name.includes('卧')) return 'bedroomWood';
  if (['厨房', '主卫', '公卫', '阳台'].includes(name)) return 'stone';
  return 'wood';
}

function RoomFloors({ cells, roomNames }) {
  const bases = useMemo(
    () => ({
      stoneWood: stoneWoodFloorMaps(1, 1),
      bedroomWood: bedroomWoodFloorMaps(1, 1),
      wood: woodFloorMaps(1, 1),
      stone: stoneFloorMaps(1, 1),
    }),
    [],
  );

  const merged = useMemo(() => {
    const groups = { stoneWood: [], bedroomWood: [], wood: [], stone: [] };
    for (const cell of cells) {
      const name = roomNames[cell.roomId] || '';
      const kind = floorKind(name);
      const tile = FLOOR_TILE[kind];
      const geometry = new THREE.PlaneGeometry(cell.w / SCALE, cell.d / SCALE);
      geometry.rotateX(-Math.PI / 2);
      geometry.translate(cell.x / SCALE, 0.003, cell.y / SCALE);
      const position = geometry.attributes.position;
      const uv = geometry.attributes.uv;
      for (let i = 0; i < position.count; i += 1) {
        uv.setXY(i, position.getX(i) / tile, position.getZ(i) / tile);
      }
      groups[kind].push(geometry);
    }
    const output = {};
    for (const [kind, list] of Object.entries(groups)) {
      output[kind] = list.length ? mergeGeometries(list, false) : null;
      list.forEach((geometry) => geometry.dispose());
    }
    return output;
  }, [cells, roomNames]);

  useEffect(
    () => () => {
      Object.values(merged).forEach((geometry) => geometry?.dispose());
    },
    [merged],
  );

  return (
    <>
      {Object.entries(merged).map(([kind, geometry]) => {
        const maps = bases[kind];
        if (!geometry || !maps) return null;
        const stone = kind === 'stone' || kind === 'stoneWood';
        return (
          <mesh key={kind} geometry={geometry} receiveShadow>
            <meshStandardMaterial
              map={maps.map}
              roughnessMap={maps.roughnessMap}
              bumpMap={maps.bumpMap}
              bumpScale={stone ? 0.012 : 0.02}
              color="#ffffff"
              roughness={stone ? 0.5 : 0.62}
              metalness={stone ? 0.04 : 0.02}
              envMapIntensity={0.18}
            />
          </mesh>
        );
      })}
    </>
  );
}

/**
 * Split the orthogonal wall grid into room cells. Cells connected without a
 * wall form a room; open-plan components (living + dining) are split by the
 * nearest furniture point so both areas still get their own block.
 */
function buildRoomCells(objects) {
  const walls = (objects || []).filter((obj) => obj.type === 'wall');
  const xsSet = new Set();
  const ysSet = new Set();
  const verticalWalls = [];
  const horizontalWalls = [];

  for (const wall of walls) {
    const [x1, y1] = wall.start || [];
    const [x2, y2] = wall.end || [];
    if (![x1, y1, x2, y2].every(Number.isFinite)) continue;
    xsSet.add(x1);
    xsSet.add(x2);
    ysSet.add(y1);
    ysSet.add(y2);
    if (Math.abs(x1 - x2) < 1) {
      verticalWalls.push({ x: x1, y1: Math.min(y1, y2), y2: Math.max(y1, y2) });
    } else if (Math.abs(y1 - y2) < 1) {
      horizontalWalls.push({ y: y1, x1: Math.min(x1, x2), x2: Math.max(x1, x2) });
    }
  }

  const xs = [...xsSet].sort((a, b) => a - b);
  const ys = [...ysSet].sort((a, b) => a - b);
  if (xs.length < 2 || ys.length < 2) return [];

  const points = [];
  for (const obj of objects || []) {
    if (obj.type !== 'furniture' || !obj.roomId || obj.subType === 'curtain') continue;
    points.push({ x: Number(obj.x) || 0, y: Number(obj.y) || 0, roomId: obj.roomId });
  }
  if (!points.length) return [];

  const cells = [];
  for (let i = 0; i < xs.length - 1; i += 1) {
    for (let j = 0; j < ys.length - 1; j += 1) {
      const x1 = xs[i];
      const x2 = xs[i + 1];
      const y1 = ys[j];
      const y2 = ys[j + 1];
      const w = x2 - x1;
      const h = y2 - y1;
      if (w < 20 || h < 20) continue;
      cells.push({ key: `${i}-${j}`, i, j, x1, x2, y1, y2, w, h });
    }
  }
  if (!cells.length) return [];

  const cellAt = (x, y) => {
    for (const cell of cells) {
      if (x >= cell.x1 - 1 && x <= cell.x2 + 1 && y >= cell.y1 - 1 && y <= cell.y2 + 1) {
        return cell;
      }
    }
    let best = null;
    let bestDist = Infinity;
    for (const cell of cells) {
      const cx = (cell.x1 + cell.x2) / 2;
      const cy = (cell.y1 + cell.y2) / 2;
      const dist = (x - cx) ** 2 + (y - cy) ** 2;
      if (dist < bestDist) {
        bestDist = dist;
        best = cell;
      }
    }
    return best;
  };

  const pointsByCell = new Map();
  for (const point of points) {
    const cell = cellAt(point.x, point.y);
    if (!cell) continue;
    if (!pointsByCell.has(cell.key)) pointsByCell.set(cell.key, new Map());
    const counts = pointsByCell.get(cell.key);
    counts.set(point.roomId, (counts.get(point.roomId) || 0) + 1);
  }

  const blocked = (a, b) => {
    if (a.i === b.i && Math.abs(a.j - b.j) === 1) {
      const sharedY = a.j < b.j ? a.y2 : a.y1;
      return horizontalWalls.some(
        (wall) =>
          Math.abs(wall.y - sharedY) < 1 &&
          wall.x1 <= a.x1 + 1 &&
          wall.x2 >= a.x2 - 1,
      );
    }
    if (a.j === b.j && Math.abs(a.i - b.i) === 1) {
      const sharedX = a.i < b.i ? a.x2 : a.x1;
      return verticalWalls.some(
        (wall) =>
          Math.abs(wall.x - sharedX) < 1 &&
          wall.y1 <= a.y1 + 1 &&
          wall.y2 >= a.y2 - 1,
      );
    }
    return true;
  };

  const byKey = new Map(cells.map((cell) => [cell.key, cell]));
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
      const neighbors = [
        byKey.get(`${current.i - 1}-${current.j}`),
        byKey.get(`${current.i + 1}-${current.j}`),
        byKey.get(`${current.i}-${current.j - 1}`),
        byKey.get(`${current.i}-${current.j + 1}`),
      ];
      for (const neighbor of neighbors) {
        if (!neighbor || visited.has(neighbor.key) || blocked(current, neighbor)) continue;
        visited.add(neighbor.key);
        stack.push(neighbor);
      }
    }
    components.push(component);
  }

  const nearestRoom = (x, y) => {
    let best = null;
    let bestDist = Infinity;
    for (const point of points) {
      const dist = (point.x - x) ** 2 + (point.y - y) ** 2;
      if (dist < bestDist) {
        bestDist = dist;
        best = point;
      }
    }
    return best?.roomId ?? null;
  };

  const result = [];
  for (const component of components) {
    const roomCounts = new Map();
    for (const cell of component) {
      const counts = pointsByCell.get(cell.key);
      if (!counts) continue;
      for (const [roomId, count] of counts) {
        roomCounts.set(roomId, (roomCounts.get(roomId) || 0) + count);
      }
    }
    const roomIds = [...roomCounts.keys()];
    for (const cell of component) {
      const roomId =
        roomIds.length === 1
          ? roomIds[0]
          : nearestRoom((cell.x1 + cell.x2) / 2, (cell.y1 + cell.y2) / 2);
      if (roomId === null) continue;
      result.push({
        key: cell.key,
        roomId,
        x: (cell.x1 + cell.x2) / 2,
        y: (cell.y1 + cell.y2) / 2,
        w: cell.w,
        d: cell.h,
      });
    }
  }
  return result;
}

let mosaicTexture = null;
function getMosaicTexture() {
  if (mosaicTexture) return mosaicTexture;
  if (typeof document === 'undefined') return null;
  const size = 128;
  const blocks = 6;
  const block = size / blocks;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  const hash = (x, y) => {
    const value = Math.sin(x * 127.1 + y * 311.7) * 43758.5453;
    return value - Math.floor(value);
  };
  for (let y = 0; y < blocks; y += 1) {
    for (let x = 0; x < blocks; x += 1) {
      const value = 82 + Math.floor(hash(x, y) * 92);
      ctx.fillStyle = `rgb(${value}, ${value}, ${value})`;
      ctx.fillRect(x * block, y * block, block, block);
    }
  }
  const blurred = document.createElement('canvas');
  blurred.width = size;
  blurred.height = size;
  const blurCtx = blurred.getContext('2d');
  blurCtx.filter = 'blur(3px)';
  blurCtx.drawImage(canvas, 0, 0);
  mosaicTexture = new THREE.CanvasTexture(blurred);
  mosaicTexture.wrapS = THREE.RepeatWrapping;
  mosaicTexture.wrapT = THREE.RepeatWrapping;
  mosaicTexture.magFilter = THREE.LinearFilter;
  mosaicTexture.minFilter = THREE.LinearFilter;
  mosaicTexture.needsUpdate = true;
  return mosaicTexture;
}

function MosaicRoom({ room, texture, active, selected, onHover, onLeave, onSelect }) {
  const material = useRef(null);
  const invalidate = useThree((state) => state.invalidate);

  useEffect(() => {
    invalidate();
  }, [active, invalidate, selected]);

  useFrame((_, delta) => {
    const meshMaterial = material.current;
    if (!meshMaterial) return;
    const target = active ? 0.58 : selected ? 0.16 : 0;
    if (Math.abs(meshMaterial.opacity - target) < 0.004) {
      if (meshMaterial.opacity !== target) {
        meshMaterial.opacity = target;
        invalidate();
      }
      return;
    }
    meshMaterial.opacity = THREE.MathUtils.damp(meshMaterial.opacity, target, 12, delta);
    invalidate();
  });

  return (
    <mesh
      geometry={room.geometry}
      onPointerOver={(event) => {
        event.stopPropagation();
        document.body.style.cursor = 'pointer';
        onHover(room.roomId);
      }}
      onPointerOut={(event) => {
        event.stopPropagation();
        document.body.style.cursor = '';
        onLeave();
      }}
      onClick={(event) => {
        event.stopPropagation();
        onSelect(room.roomId);
      }}
    >
      <meshBasicMaterial
        ref={material}
        map={texture}
        color="#e8e8e8"
        transparent
        opacity={0}
        depthWrite={false}
        toneMapped={false}
        side={THREE.DoubleSide}
      />
    </mesh>
  );
}

function RoomBlocks({ cells, roomNames, selectedRoomId, onRoomSelect }) {
  const [hoveredRoomId, setHoveredRoomId] = useState(null);
  const leaveTimer = useRef(null);
  const texture = useMemo(() => getMosaicTexture(), []);

  const rooms = useMemo(() => {
    const groups = new Map();
    for (const cell of cells) {
      if (!groups.has(cell.roomId)) groups.set(cell.roomId, []);
      groups.get(cell.roomId).push(cell);
    }
    const output = [];
    for (const [roomId, roomCells] of groups) {
      const geometries = roomCells.map((cell) => {
        const geometry = new THREE.PlaneGeometry(cell.w / SCALE, cell.d / SCALE);
        geometry.rotateX(-Math.PI / 2);
        geometry.translate(cell.x / SCALE, 0.03, cell.y / SCALE);
        const position = geometry.attributes.position;
        const uv = geometry.attributes.uv;
        for (let i = 0; i < position.count; i += 1) {
          uv.setXY(i, position.getX(i) / 1.2, position.getZ(i) / 1.2);
        }
        return geometry;
      });
      const geometry = mergeGeometries(geometries, false);
      geometries.forEach((item) => item.dispose());
      const total = roomCells.reduce(
        (acc, cell) => ({ x: acc.x + cell.x, y: acc.y + cell.y }),
        { x: 0, y: 0 },
      );
      output.push({
        roomId,
        geometry,
        name: roomNames[roomId] || '房间',
        x: total.x / roomCells.length / SCALE,
        z: total.y / roomCells.length / SCALE,
      });
    }
    return output;
  }, [cells, roomNames]);

  useEffect(
    () => () => {
      window.clearTimeout(leaveTimer.current);
      document.body.style.cursor = '';
      rooms.forEach((room) => room.geometry?.dispose());
    },
    [rooms],
  );

  const hover = (roomId) => {
    window.clearTimeout(leaveTimer.current);
    setHoveredRoomId(roomId);
  };

  const leave = () => {
    window.clearTimeout(leaveTimer.current);
    leaveTimer.current = window.setTimeout(() => setHoveredRoomId(null), 90);
  };

  const hovered = rooms.find((room) => room.roomId === hoveredRoomId) || null;

  return (
    <>
      {rooms.map((room) => (
        <MosaicRoom
          key={room.roomId}
          room={room}
          texture={texture}
          active={hoveredRoomId === room.roomId}
          selected={selectedRoomId === room.roomId}
          onHover={hover}
          onLeave={leave}
          onSelect={(roomId) =>
            onRoomSelect({ id: roomId, name: roomNames[roomId] || '房间' })
          }
        />
      ))}
      {hovered && (
        <Html
          position={[hovered.x, 0.35, hovered.z]}
          center
          zIndexRange={[60, 0]}
          style={{ pointerEvents: 'none' }}
        >
          <div className="view3d-room-label" data-testid="room-tooltip">
            <strong>{hovered.name}</strong>
            <span>点击查看设备</span>
          </div>
        </Html>
      )}
    </>
  );
}

function lightColor(colorTemp) {
  const t = THREE.MathUtils.clamp(
    ((Number(colorTemp) || 4000) - 2700) / (6500 - 2700),
    0,
    1,
  );
  return new THREE.Color('#ffb46b').lerp(new THREE.Color('#e8f0ff'), t);
}

let poolTexture = null;
function getPoolTexture() {
  if (poolTexture) return poolTexture;
  if (typeof document === 'undefined') return null;
  const size = 128;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  const gradient = ctx.createRadialGradient(
    size / 2,
    size / 2,
    0,
    size / 2,
    size / 2,
    size / 2,
  );
  gradient.addColorStop(0, 'rgba(255,255,255,1)');
  gradient.addColorStop(0.45, 'rgba(255,255,255,0.55)');
  gradient.addColorStop(1, 'rgba(255,255,255,0)');
  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, size, size);
  poolTexture = new THREE.CanvasTexture(canvas);
  poolTexture.needsUpdate = true;
  return poolTexture;
}

function RoomLighting({ objects }) {
  const devices = useDeviceStore((state) => state.byId);
  const texture = useMemo(() => getPoolTexture(), []);
  const regions = useMemo(() => roomRegions(objects), [objects]);

  const lights = useMemo(() => {
    const byId = new Map((objects || []).map((obj) => [obj.id, obj]));
    const result = [];
    for (const device of Object.values(devices || {})) {
      if (device.typeKey !== 'light' || !device.state?.power) continue;
      const obj = byId.get(device.objectId);
      const roomId = device.roomId ?? obj?.roomId;
      const region = regions.get(roomId);
      if (!region) continue;
      const brightness = THREE.MathUtils.clamp(
        (Number(device.state.brightness) || 100) / 100,
        0.12,
        1,
      );
      result.push({
        id: device.id,
        x: obj ? (Number(obj.x) || 0) / SCALE : region.cx,
        z: obj ? (Number(obj.y) || 0) / SCALE : region.cz,
        color: lightColor(device.state.color_temp),
        brightness,
        radius: region.radius,
      });
    }
    return result;
  }, [devices, objects, regions]);

  return (
    <>
      {lights.map((light) => (
        <group key={light.id}>
          <pointLight
            position={[light.x, 2.3, light.z]}
            color={light.color}
            intensity={light.brightness * 22}
            distance={light.radius * 2.8}
            decay={2}
          />
          {texture && (
            <mesh position={[light.x, 0.018, light.z]} rotation={[-Math.PI / 2, 0, 0]}>
              <circleGeometry args={[light.radius, 48]} />
              <meshBasicMaterial
                map={texture}
                color={light.color}
                transparent
                opacity={0.14 + light.brightness * 0.22}
                blending={THREE.AdditiveBlending}
                depthWrite={false}
                toneMapped={false}
              />
            </mesh>
          )}
        </group>
      ))}
    </>
  );
}

function SceneContent({
  objects,
  view,
  selectedId,
  onSelect,
  roomNames,
  selectedRoomId,
  onRoomSelect,
}) {
  const bounds = useMemo(() => floorplanBounds(objects), [objects]);
  const floorMaps = useMemo(
    () => woodFloorMaps(Math.max(4, Math.round(bounds.wm * 8)), Math.max(4, Math.round(bounds.dm * 8))),
    [bounds],
  );
  const roomCells = useMemo(() => buildRoomCells(objects), [objects]);
  const maxDim = Math.max(bounds.wm, bounds.dm);
  const walls = useMemo(() => objects.filter((obj) => obj.type === 'wall'), [objects]);
  // Ceiling lamps are intentionally hidden in the panorama: the room
  // brightness itself communicates whether the light is on.
  const items = useMemo(
    () => objects.filter((obj) => obj.type !== 'wall' && obj.subType !== 'light'),
    [objects],
  );

  return (
    <>
      <SceneEnvironment intensity={0.08} />
      <CameraRig bounds={bounds} view={view} />
      <StaticShadows objects={objects} />
      <DeviceInvalidator />

      <ambientLight intensity={0.035} color="#c9d2e0" />
      <hemisphereLight args={['#c9d2e0', '#080808', 0.07]} />
      <directionalLight
        position={[bounds.cx + maxDim, maxDim * 1.2, bounds.cz + maxDim * 0.7]}
        color="#b8c4d6"
        intensity={0.26}
        castShadow
        shadow-mapSize-width={2048}
        shadow-mapSize-height={2048}
        shadow-camera-far={120}
        shadow-camera-left={-maxDim}
        shadow-camera-right={maxDim}
        shadow-camera-top={maxDim}
        shadow-camera-bottom={-maxDim}
        shadow-bias={-0.0002}
        shadow-normalBias={0.03}
      />
      <directionalLight
        position={[bounds.cx - maxDim, maxDim * 0.6, bounds.cz - maxDim]}
        color="#8a93a3"
        intensity={0.04}
      />

      <mesh position={[bounds.cx, -0.09, bounds.cz]} receiveShadow>
        <boxGeometry args={[bounds.wm + 0.7, 0.18, bounds.dm + 0.7]} />
        <meshStandardMaterial
          map={floorMaps?.map}
          roughnessMap={floorMaps?.roughnessMap}
          bumpMap={floorMaps?.bumpMap}
          bumpScale={0.02}
          color="#ffffff"
          roughness={0.74}
          metalness={0.02}
          envMapIntensity={0.08}
        />
        <Edges color="#2a2a2a" threshold={20} />
      </mesh>

      <RoomFloors cells={roomCells} roomNames={roomNames} />

      <Walls25D walls={walls} />

      <RoomBlocks
        cells={roomCells}
        roomNames={roomNames}
        selectedRoomId={selectedRoomId}
        onRoomSelect={onRoomSelect}
      />

      {items.map((obj) => (
        <SceneItem
          key={obj.id}
          obj={obj}
          selected={obj.id === selectedId}
          onSelect={onSelect}
        />
      ))}

      <RoomLighting objects={objects} />

      <ContactShadows
        position={[bounds.cx, 0.01, bounds.cz]}
        opacity={0.32}
        scale={maxDim * 1.4}
        blur={2.6}
        far={maxDim * 0.8}
        resolution={1024}
        color="#1a120c"
        frames={1}
      />

      <SceneEffects simple />
    </>
  );
}

export default function Scene25D({
  objects,
  view,
  selectedId,
  onSelect,
  roomNames = {},
  selectedRoomId = null,
  onRoomSelect = () => {},
}) {
  const perfMode = useMemo(
    () =>
      typeof window !== 'undefined' &&
      new URLSearchParams(window.location.search).has('perf'),
    [],
  );

  return (
    <Canvas
      frameloop={perfMode ? 'always' : 'demand'}
      orthographic
      shadows="percentage"
      dpr={[1, 1.5]}
      gl={{
        antialias: true,
        powerPreference: 'high-performance',
        toneMapping: THREE.AgXToneMapping,
        toneMappingExposure: 1.05,
      }}
      camera={{ position: [0, 40, 0], zoom: 1, near: 0.1, far: 200 }}
      onPointerMissed={() => onSelect(null)}
    >
      <color attach="background" args={['#0a0a0a']} />
      <SceneContent
        objects={objects}
        view={view}
        selectedId={selectedId}
        onSelect={onSelect}
        roomNames={roomNames}
        selectedRoomId={selectedRoomId}
        onRoomSelect={onRoomSelect}
      />
      {perfMode && <PerfProbe />}
    </Canvas>
  );
}
