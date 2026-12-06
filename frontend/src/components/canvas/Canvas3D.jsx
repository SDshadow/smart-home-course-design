import React, { Suspense, useRef, useState } from 'react';
import { Canvas, useThree } from '@react-three/fiber';
import { ContactShadows, Grid, OrbitControls } from '@react-three/drei';
import * as THREE from 'three';

import { useDesignStore } from '../../store/useDesignStore';
import { useUIStore } from '../../store/useUIStore';
import { propagateWallMove } from '../../engine/dependencyEngine';
import DeviceEffect3D from '../devices/DeviceEffect3D';
import FurnitureModel3D from './FurnitureModels3D';
import { getObjectBounds3D } from './furnitureBounds3D';

const SCALE = 100;
const WALL_HEIGHT = 2.7;

function Wall3D({ obj, isSelected, onClick }) {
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
          color={isSelected ? '#8b5cf6' : '#e7e5e4'}
          roughness={0.88}
          metalness={0.02}
          transparent={xray}
          opacity={xray ? 0.3 : 1}
          depthWrite={!xray}
          side={THREE.DoubleSide}
        />
      </mesh>
      <mesh position={[midX, 0.04, midZ]} rotation={[0, angle, 0]} receiveShadow>
        <boxGeometry args={[length + 0.02, 0.08, thickness + 0.04]} />
        <meshStandardMaterial color="#d6d3d1" roughness={0.9} transparent={xray} opacity={xray ? 0.35 : 1} depthWrite={!xray} />
      </mesh>
      <mesh position={[midX, WALL_HEIGHT + 0.02, midZ]} rotation={[0, angle, 0]} castShadow>
        <boxGeometry args={[length + 0.02, 0.04, thickness + 0.03]} />
        <meshStandardMaterial color="#cbd5e1" roughness={0.8} transparent={xray} opacity={xray ? 0.4 : 1} depthWrite={!xray} />
      </mesh>
    </group>
  );
}

function DraggableObject({ obj, objects, isSelected, onClick, onGrabStart, onDragStart, onDrag, onDragEnd }) {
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
        <Wall3D obj={obj} isSelected={isSelected} onClick={onClick} />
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

function SceneContent({ objects, selectedIds, selectObject, clearSelection, updateObject, startDragHistory, viewMode }) {
  const [isDragging, setIsDragging] = useState(false);
  const hasObjects = objects.length > 0;

  return (
    <>
      <ambientLight intensity={0.58} />
      <directionalLight
        position={[9, 13, 8]}
        intensity={1.5}
        castShadow
        shadow-mapSize-width={2048}
        shadow-mapSize-height={2048}
        shadow-camera-far={60}
        shadow-camera-left={-16}
        shadow-camera-right={16}
        shadow-camera-top={16}
        shadow-camera-bottom={-16}
        shadow-bias={-0.0004}
      />
      <directionalLight position={[-7, 8, -6]} intensity={0.35} />
      <hemisphereLight args={['#c7e6ff', '#b98b5f', 0.32]} />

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
        <meshStandardMaterial color="#f5f5f4" roughness={0.96} />
      </mesh>

      <Grid
        infiniteGrid
        fadeDistance={60}
        fadeStrength={2}
        sectionColor="#d6d3d1"
        cellColor="#e7e5e4"
        sectionSize={1}
        cellSize={0.2}
        position={[0, 0.001, 0]}
      />

      {hasObjects && (
        <ContactShadows position={[0, 0.002, 0]} opacity={0.22} scale={45} blur={2.4} far={8} />
      )}

      <OrbitControls
        makeDefault
        enableDamping
        dampingFactor={0.08}
        minDistance={2.5}
        maxDistance={38}
        minPolarAngle={0.15}
        maxPolarAngle={Math.PI / 2 - 0.06}
        target={[4, 0.75, 3]}
        enabled={!isDragging}
      />
    </>
  );
}

export default function Canvas3D() {
  const { viewMode } = useUIStore();
  const { objects, selectedIds, selectObject, clearSelection, updateObject, _pushHistory } = useDesignStore();

  return (
    <div className="absolute inset-0 w-full h-full" data-testid="canvas-3d">
      <Canvas shadows dpr={[1, 1.75]} camera={{ position: [10, 12, 13.5], fov: 45 }}>
        <color attach="background" args={['#0b0f1a']} />
        <fog attach="fog" args={['#0b0f1a', 38, 70]} />
        <SceneContent
          objects={objects}
          selectedIds={selectedIds}
          selectObject={selectObject}
          clearSelection={clearSelection}
          updateObject={updateObject}
          startDragHistory={_pushHistory}
          viewMode={viewMode}
        />
      </Canvas>
    </div>
  );
}
