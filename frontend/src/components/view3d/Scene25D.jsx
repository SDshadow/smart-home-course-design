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
 * contribute so the orthographic frustum never clips the model.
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

/* eslint-disable react-hooks/immutability -- orthographic camera frustum is imperative three.js state */
function CameraRig({ bounds, view }) {
  const { camera, size, invalidate } = useThree();

  useEffect(() => {
    const [dx, dz] = VIEW_DIRECTIONS[view] || VIEW_DIRECTIONS.south;
    const maxDim = Math.max(bounds.wm, bounds.dm);
    const distance = maxDim * 1.15;
    const height = maxDim * 1.45;

    camera.position.set(bounds.cx + dx * distance, height, bounds.cz + dz * distance);
    camera.up.set(0, 1, 0);
    camera.lookAt(bounds.cx, 0.8, bounds.cz);

    const aspect = Math.max(0.35, size.width / Math.max(1, size.height));
    const horizontal =
      view === 'east' || view === 'west' ? bounds.dm * 1.16 : bounds.wm * 1.16;
    const vertical =
      view === 'east' || view === 'west' ? bounds.wm * 1.16 : bounds.dm * 1.16;
    const viewWidth = Math.max(horizontal, vertical * aspect);

    camera.left = -viewWidth / 2;
    camera.right = viewWidth / 2;
    camera.top = viewWidth / (2 * aspect);
    camera.bottom = -viewWidth / (2 * aspect);
    camera.near = -1000;
    camera.far = 5000;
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
        <meshStandardMaterial
          color="#e8e8e8"
          transparent
          opacity={0.24}
          depthWrite={false}
          roughness={0.82}
          metalness={0.02}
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

function SceneContent({ objects, view, selectedId, onSelect, quality }) {
  const bounds = useMemo(() => floorplanBounds(objects), [objects]);
  const floorMaps = useMemo(
    () => woodFloorMaps(Math.max(4, Math.round(bounds.wm * 8)), Math.max(4, Math.round(bounds.dm * 8))),
    [bounds],
  );
  const maxDim = Math.max(bounds.wm, bounds.dm);
  const walls = objects.filter((obj) => obj.type === 'wall');
  const items = objects.filter((obj) => obj.type !== 'wall');

  return (
    <>
      <SceneEnvironment intensity={0.55} />
      <CameraRig bounds={bounds} view={view} />
      <StaticShadows objects={objects} />
      <DeviceInvalidator />

      <ambientLight intensity={0.18} color="#ffffff" />
      <hemisphereLight args={['#ffffff', '#1a1a1a', 0.32]} />
      <directionalLight
        position={[bounds.cx + maxDim, maxDim * 1.2, bounds.cz + maxDim * 0.7]}
        color="#ffffff"
        intensity={2.1}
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
      <directionalLight position={[bounds.cx - maxDim, maxDim * 0.6, bounds.cz - maxDim]} color="#a3a3a3" intensity={0.35} />
      <pointLight position={[bounds.cx, 4, bounds.cz]} color="#ffffff" intensity={8} distance={maxDim * 2.2} decay={2} />

      <mesh position={[bounds.cx, -0.09, bounds.cz]} receiveShadow>
        <boxGeometry args={[bounds.wm + 0.7, 0.18, bounds.dm + 0.7]} />
        <meshStandardMaterial
          map={floorMaps?.map}
          roughnessMap={floorMaps?.roughnessMap}
          bumpMap={floorMaps?.bumpMap}
          bumpScale={0.02}
          color="#ffffff"
          roughness={0.58}
          metalness={0.03}
          envMapIntensity={0.6}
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

      <ContactShadows
        position={[bounds.cx, 0.004, bounds.cz]}
        opacity={0.35}
        scale={maxDim * 1.4}
        blur={2.6}
        far={maxDim * 0.8}
        resolution={1024}
        color="#1a120c"
        frames={1}
      />

      <SceneEffects quality={quality} />
    </>
  );
}

export default function Scene25D({ objects, view, selectedId, onSelect }) {
  const quality = useUIStore((state) => state.renderQuality);

  return (
    <Canvas
      frameloop="demand"
      orthographic
      shadows="percentage"
      dpr={[1, 1.5]}
      gl={{
        antialias: true,
        powerPreference: 'high-performance',
        toneMapping: THREE.AgXToneMapping,
        toneMappingExposure: 1.05,
      }}
      camera={{ position: [0, 20, 20], zoom: 1, near: -1000, far: 5000 }}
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




