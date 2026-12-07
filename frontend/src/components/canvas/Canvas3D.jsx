import React, { Suspense, useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useThree } from '@react-three/fiber';
import { ContactShadows, OrbitControls } from '@react-three/drei';
import * as THREE from 'three';

import { useDesignStore } from '../../store/useDesignStore';
import { useUIStore } from '../../store/useUIStore';
import { propagateWallMove } from '../../engine/dependencyEngine';
import { plasterMaps, woodFloorMaps } from '../../utils/proceduralTextures';
import DeviceEffect3D from '../devices/DeviceEffect3D';
import FurnitureModel3D from './FurnitureModels3D';
import SceneEffects from './SceneEffects';
import SceneEnvironment from './SceneEnvironment';
import { getObjectBounds3D } from './furnitureBounds3D';

const SCALE = 100;
const WALL_HEIGHT = 2.7;

const QUALITY = {
  high: { dpr: 1.6, shadowMap: 2048, contact: 1024, contactFrames: undefined },
  medium: { dpr: 1.15, shadowMap: 1024, contact: 512, contactFrames: 1 },
  low: { dpr: 1, shadowMap: 1024, contact: 256, contactFrames: 1 },
};

/* eslint-disable react-hooks/immutability -- renderer and shadow-map flags are imperative three.js state */
function ShadowTuner({ objects, quality }) {
  const { gl } = useThree();

  useEffect(() => {
    gl.shadowMap.autoUpdate = false;
    gl.shadowMap.needsUpdate = true;
  }, [gl]);

  useEffect(() => {
    gl.shadowMap.needsUpdate = true;
  }, [gl, objects, quality]);

  return null;
}
/* eslint-enable react-hooks/immutability */

function FpsHud({ quality }) {
  const [fps, setFps] = useState(0);

  useEffect(() => {
    let frames = 0;
    let last = performance.now();
    let raf = 0;
    const tick = (now) => {
      frames += 1;
      if (now - last >= 500) {
        setFps(Math.round((frames * 1000) / (now - last)));
        frames = 0;
        last = now;
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, []);

  const label = quality === 'high' ? '高' : quality === 'medium' ? '中' : '低';
  return <div className="fps-hud">{fps} FPS · 画质{label}</div>;
}


function Wall3D({ obj, isSelected, onClick, wallMaps }) {
  const xray = useUIStore((state) => state.xrayWalls);
  const [x1, y1] = obj.start;
  const [x2, y2] = obj.end;
  const length = Math.hypot(x2 - x1, y2 - y1) / SCALE;
  const angle = -Math.atan2(y2 - y1, x2 - x1);
  const midX = (x1 + x2) / 2 / SCALE;
  const midZ = (y1 + y2) / 2 / SCALE;
  const thickness = Math.max(0.1, (obj.depth || 15) / SCALE);

  return (
    <group>
      <mesh
        position={[midX, WALL_HEIGHT / 2, midZ]}
        rotation={[0, angle, 0]}
        onClick={(event) => {
          event.stopPropagation();
          onClick(obj.id);
        }}
        castShadow
        receiveShadow
      >
        <boxGeometry args={[length, WALL_HEIGHT, thickness]} />
        <meshStandardMaterial
          color={isSelected ? '#8b5cf6' : '#e6dccb'}
          map={wallMaps?.map}
          roughnessMap={wallMaps?.roughnessMap}
          bumpMap={wallMaps?.bumpMap}
          bumpScale={0.012}
          roughness={0.82}
          metalness={0.02}
          envMapIntensity={0.55}
          transparent={xray}
          opacity={xray ? 0.3 : 1}
          depthWrite={!xray}
          side={THREE.DoubleSide}
        />
      </mesh>
      <mesh position={[midX, 0.04, midZ]} rotation={[0, angle, 0]} receiveShadow>
        <boxGeometry args={[length + 0.02, 0.08, thickness + 0.04]} />
        <meshStandardMaterial
          color="#c8b69c"
          roughness={0.55}
          metalness={0.03}
          envMapIntensity={0.7}
          transparent={xray}
          opacity={xray ? 0.35 : 1}
          depthWrite={!xray}
        />
      </mesh>
      <mesh position={[midX, WALL_HEIGHT + 0.02, midZ]} rotation={[0, angle, 0]} castShadow>
        <boxGeometry args={[length + 0.02, 0.04, thickness + 0.03]} />
        <meshStandardMaterial
          color="#d9cdbb"
          roughness={0.6}
          transparent={xray}
          opacity={xray ? 0.4 : 1}
          depthWrite={!xray}
        />
      </mesh>
    </group>
  );
}

function DraggableObject({ obj, objects, isSelected, onClick, onGrabStart, onDragStart, onDrag, onDragEnd, wallMaps }) {
  const { camera, gl } = useThree();
  const [isDragging, setIsDragging] = useState(false);
  const floorPlane = useRef(new THREE.Plane(new THREE.Vector3(0, 1, 0), 0));
  const raycaster = useRef(new THREE.Raycaster());
  const dragOffset = useRef(new THREE.Vector3());
  const dragHistoryStarted = useRef(false);
  const wallDrag = useRef(null);
  const isWall = obj.type === 'wall';

  const width = obj.width || 100;
  const height = obj.height || 100;
  const x = (obj.x || 0) / SCALE;
  const z = (obj.y || 0) / SCALE;
  const bounds = getObjectBounds3D(obj);

  const getNormalizedPointer = (event) => {
    const rect = gl.domElement.getBoundingClientRect();
    return {
      x: ((event.clientX - rect.left) / rect.width) * 2 - 1,
      y: -((event.clientY - rect.top) / rect.height) * 2 + 1,
    };
  };

  const handlePointerDown = (event) => {
    event.stopPropagation();
    onClick(obj.id);
    onGrabStart();

    const pointer = getNormalizedPointer(event);
    const intersection = new THREE.Vector3();
    raycaster.current.setFromCamera(pointer, camera);
    raycaster.current.ray.intersectPlane(floorPlane.current, intersection);

    if (isWall) {
      wallDrag.current = {
        start: [...obj.start],
        end: [...obj.end],
        midX: (obj.start[0] + obj.end[0]) / 2,
        midY: (obj.start[1] + obj.end[1]) / 2,
      };
    } else {
      dragOffset.current.set(intersection.x - x, 0, intersection.z - z);
    }

    dragHistoryStarted.current = false;
    setIsDragging(true);
    event.currentTarget.setPointerCapture(event.pointerId);
  };

  const handlePointerMove = (event) => {
    if (!isDragging) return;

    const pointer = getNormalizedPointer(event);
    const intersection = new THREE.Vector3();
    raycaster.current.setFromCamera(pointer, camera);
    raycaster.current.ray.intersectPlane(floorPlane.current, intersection);

    if (!dragHistoryStarted.current) {
      onDragStart();
      dragHistoryStarted.current = true;
    }

    if (isWall && wallDrag.current) {
      const dx = Math.round(((intersection.x * SCALE - wallDrag.current.midX) / 20)) * 20;
      const dy = Math.round(((intersection.z * SCALE - wallDrag.current.midY) / 20)) * 20;
      if (dx === 0 && dy === 0) return;

      const oldWall = { start: wallDrag.current.start, end: wallDrag.current.end };
      const newWall = {
        start: [oldWall.start[0] + dx, oldWall.start[1] + dy],
        end: [oldWall.end[0] + dx, oldWall.end[1] + dy],
      };
      onDrag(obj.id, newWall);
      for (const update of propagateWallMove(obj.id, oldWall, newWall, objects)) {
        onDrag(update.id, update.updates);
      }
      wallDrag.current = { ...wallDrag.current, ...newWall, midX: (newWall.start[0] + newWall.end[0]) / 2, midY: (newWall.start[1] + newWall.end[1]) / 2 };
      return;
    }

    const nextX = Math.round(((intersection.x - dragOffset.current.x) * SCALE) / 20) * 20;
    const nextY = Math.round(((intersection.z - dragOffset.current.z) * SCALE) / 20) * 20;
    onDrag(obj.id, { x: nextX, y: nextY });
  };

  const handlePointerUp = (event) => {
    if (!isDragging) return;
    setIsDragging(false);
    dragHistoryStarted.current = false;
    wallDrag.current = null;
    onDragEnd();
    event.currentTarget.releasePointerCapture(event.pointerId);
  };

  return (
    <group
      position={isWall ? [0, 0, 0] : [x, 0, z]}
      rotation={isWall ? [0, 0, 0] : [0, -((obj.rotation || 0) * Math.PI) / 180, 0]}
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={handlePointerUp}
      onPointerCancel={handlePointerUp}
    >
      {isWall ? (
        <Wall3D obj={obj} isSelected={isSelected} onClick={onClick} wallMaps={wallMaps} />
      ) : (
        <>
          <FurnitureModel3D obj={obj} />
          <DeviceEffect3D obj={obj} />
          {isSelected && (
            <mesh position={[0, bounds.y, 0]}>
              <boxGeometry args={[width / SCALE + 0.1, bounds.height + 0.1, height / SCALE + 0.1]} />
              <meshBasicMaterial color="#8b5cf6" wireframe transparent opacity={0.5} />
            </mesh>
          )}
        </>
      )}
    </group>
  );
}

function SceneContent({ objects, selectedIds, selectObject, clearSelection, updateObject, startDragHistory, viewMode, quality }) {
  const [isDragging, setIsDragging] = useState(false);
  const hasObjects = objects.length > 0;
  const wallMaps = useMemo(() => plasterMaps(2.4), []);
  const floorMaps = useMemo(() => woodFloorMaps(140, 140), []);
  const profile = QUALITY[quality] || QUALITY.medium;

  return (
    <>
      <SceneEnvironment intensity={0.5} />
      <ShadowTuner objects={objects} quality={quality} />

      <ambientLight intensity={0.08} color="#ffe4c4" />
      <hemisphereLight args={['#ffc58a', '#241812', 0.22]} />
      <directionalLight
        position={[18, 16, 12]}
        color="#ffcf9e"
        intensity={1.7}
        castShadow
        shadow-mapSize-width={profile.shadowMap}
        shadow-mapSize-height={profile.shadowMap}
        shadow-camera-far={100}
        shadow-camera-left={-22}
        shadow-camera-right={22}
        shadow-camera-top={22}
        shadow-camera-bottom={-22}
        shadow-bias={-0.0002}
        shadow-normalBias={0.025}
      />
      <directionalLight position={[-12, 9, -10]} color="#8aa4ff" intensity={0.45} />
      <pointLight position={[8, 4, 7]} color="#ffb877" intensity={6} distance={24} decay={2} />

      <Suspense fallback={null}>
        {objects.map((obj) => (
          <DraggableObject
            key={obj.id}
            obj={obj}
            objects={objects}
            isSelected={selectedIds.includes(obj.id)}
            onClick={selectObject}
            onGrabStart={() => setIsDragging(true)}
            onDragStart={() => {
              startDragHistory();
            }}
            onDrag={updateObject}
            onDragEnd={() => setIsDragging(false)}
            wallMaps={wallMaps}
          />
        ))}
      </Suspense>

      <mesh
        rotation={[-Math.PI / 2, 0, 0]}
        position={[0, -0.012, 0]}
        receiveShadow
        onClick={(event) => {
          if (viewMode === '3D') {
            event.stopPropagation();
            clearSelection();
          }
        }}
      >
        <planeGeometry args={[400, 400]} />
        <meshStandardMaterial
          color={floorMaps ? '#ffffff' : '#f5f0e8'}
          map={floorMaps?.map}
          roughnessMap={floorMaps?.roughnessMap}
          bumpMap={floorMaps?.bumpMap}
          bumpScale={0.02}
          roughness={0.6}
          metalness={0.03}
          envMapIntensity={0.65}
        />
      </mesh>

      {hasObjects && (
        <ContactShadows
          position={[0, 0.003, 0]}
          opacity={0.38}
          scale={75}
          blur={2.8}
          far={14}
          resolution={profile.contact}
          frames={profile.contactFrames}
          color="#1a120c"
        />
      )}

      <OrbitControls
        makeDefault
        enableDamping
        dampingFactor={0.08}
        minDistance={2.5}
        maxDistance={70}
        minPolarAngle={0.15}
        maxPolarAngle={Math.PI / 2 - 0.06}
        target={[7.5, 0.8, 5.4]}
        enabled={!isDragging}
      />
    </>
  );
}

export default function Canvas3D() {
  const { viewMode, renderQuality } = useUIStore();
  const { objects, selectedIds, selectObject, clearSelection, updateObject, _pushHistory } = useDesignStore();
  const profile = QUALITY[renderQuality] || QUALITY.medium;

  return (
    <div className="absolute inset-0 w-full h-full" data-testid="canvas-3d">
      <Canvas
        key={renderQuality}
        shadows="percentage"
        dpr={[1, profile.dpr]}
        gl={{
          antialias: true,
          powerPreference: 'high-performance',
          toneMapping: THREE.AgXToneMapping,
          toneMappingExposure: 1.02,
        }}
        camera={{ position: [18, 19, 24], fov: 50 }}
      >
        <color attach="background" args={['#140e09']} />
        <fog attach="fog" args={['#140e09', 48, 120]} />
        <SceneContent
          objects={objects}
          selectedIds={selectedIds}
          selectObject={selectObject}
          clearSelection={clearSelection}
          updateObject={updateObject}
          startDragHistory={_pushHistory}
          viewMode={viewMode}
          quality={renderQuality}
        />
        <SceneEffects quality={renderQuality} />
      </Canvas>
      <FpsHud quality={renderQuality} />
    </div>
  );
}





