import React, { useEffect, useMemo } from 'react';
import { Canvas, useThree } from '@react-three/fiber';
import { ContactShadows, Edges } from '@react-three/drei';
import * as THREE from 'three';

import { useDeviceStore } from '../../store/useDeviceStore';
import { useUIStore } from '../../store/useUIStore';
import { woodFloorMaps } from '../../utils/proceduralTextures';
import FurnitureModel3D from '../canvas/FurnitureModels3D';
import SceneEffects from '../canvas/SceneEffects';
import SceneEnvironment from '../canvas/SceneEnvironment';
import { getObjectBounds3D } from '../canvas/furnitureBounds3D';
import DeviceEffect3D from '../devices/DeviceEffect3D';

const SCALE = 100;
const WALL_HEIGHT = 2.7;

const VIEW_DIRECTIONS = {
  north: [0, -1],
  south: [0, 1],
  east: [1, 0],
  west: [-1, 0],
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
    const [dx, dz] = VIEW_DIRECTIONS[view] || VIEW_DIRECTIONS.south;
    const fov = 40;
    const aspect = Math.max(0.5, size.width / Math.max(1, size.height));
    const vFov = THREE.MathUtils.degToRad(fov);
    const hFov = 2 * Math.atan(Math.tan(vFov / 2) * aspect);
    const fitHeight = bounds.dm / 2 / Math.tan(vFov / 2);
    const fitWidth = bounds.wm / 2 / Math.tan(hFov / 2);
    const distance = Math.max(fitHeight, fitWidth) * 1.12;
    const elevation = THREE.MathUtils.degToRad(56);
    const horizontal = distance * Math.cos(elevation);
    const height = distance * Math.sin(elevation);

    camera.position.set(
      bounds.cx + dx * horizontal,
      height,
      bounds.cz + dz * horizontal,
    );
    camera.up.set(0, 1, 0);
    camera.lookAt(bounds.cx, 0.55, bounds.cz);
    camera.fov = fov;
    camera.aspect = aspect;
    camera.near = 0.1;
    camera.far = 300;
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

function Wall25D({ obj }) {
  const [x1, y1] = obj.start;
  const [x2, y2] = obj.end;
  const length = Math.hypot(x2 - x1, y2 - y1) / SCALE;
  const angle = -Math.atan2(y2 - y1, x2 - x1);
  const midX = (x1 + x2) / 2 / SCALE;
  const midZ = (y1 + y2) / 2 / SCALE;
  const thickness = Math.max(0.1, (obj.depth || 15) / SCALE);

  return (
    <group>
      <mesh position={[midX, WALL_HEIGHT / 2, midZ]} rotation={[0, angle, 0]} receiveShadow>
        <boxGeometry args={[length, WALL_HEIGHT, thickness]} />
        <meshLambertMaterial
          color="#e8e8e8"
          transparent
          opacity={0.18}
          depthWrite={false}
          side={THREE.DoubleSide}
        />
      </mesh>
      <mesh position={[midX, 0.04, midZ]} rotation={[0, angle, 0]} receiveShadow>
        <boxGeometry args={[length + 0.03, 0.08, thickness + 0.04]} />
        <meshStandardMaterial color="#8a8a8a" roughness={0.55} metalness={0.02} />
      </mesh>
    </group>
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

function SceneContent({ objects, view, selectedId, onSelect, quality }) {
  const bounds = useMemo(() => floorplanBounds(objects), [objects]);
  const floorMaps = useMemo(
    () => woodFloorMaps(Math.max(4, Math.round(bounds.wm * 8)), Math.max(4, Math.round(bounds.dm * 8))),
    [bounds],
  );
  const maxDim = Math.max(bounds.wm, bounds.dm);
  const walls = objects.filter((obj) => obj.type === 'wall');
  // Ceiling lamps are intentionally hidden in the panorama: the room
  // brightness itself communicates whether the light is on.
  const items = objects.filter((obj) => obj.type !== 'wall' && obj.subType !== 'light');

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

      {walls.map((obj) => (
        <Wall25D key={obj.id} obj={obj} />
      ))}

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
        position={[bounds.cx, 0.004, bounds.cz]}
        opacity={0.32}
        scale={maxDim * 1.4}
        blur={2.6}
        far={maxDim * 0.8}
        resolution={1024}
        color="#1a120c"
        frames={1}
      />

      <SceneEffects quality={quality} bloom={false} />
    </>
  );
}

export default function Scene25D({ objects, view, selectedId, onSelect }) {
  const quality = useUIStore((state) => state.renderQuality);

  return (
    <Canvas
      frameloop="demand"
      shadows="percentage"
      dpr={[1, 1.5]}
      gl={{
        antialias: true,
        powerPreference: 'high-performance',
        toneMapping: THREE.AgXToneMapping,
        toneMappingExposure: 1.05,
      }}
      camera={{ fov: 40, near: 0.1, far: 300, position: [0, 20, 20] }}
      onPointerMissed={() => onSelect(null)}
    >
      <color attach="background" args={['#0a0a0a']} />
      <SceneContent
        objects={objects}
        view={view}
        selectedId={selectedId}
        onSelect={onSelect}
        quality={quality}
      />
    </Canvas>
  );
}
