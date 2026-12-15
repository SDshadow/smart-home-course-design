import React, { createContext, useContext, useMemo } from 'react';
import { RoundedBox } from '@react-three/drei';
import * as THREE from 'three';

import { useDeviceStore } from '../../store/useDeviceStore';
import {
  fabricMaps,
  rugMaps,
  stoneMaps,
  woodFurnitureMaps,
} from '../../utils/proceduralTextures';

const m = (cm) => (cm || 0) / 100;
const clamp = (value, low, high) => Math.max(low, Math.min(high, value));

const colorCache = new Map();

/** Keep the user's hue but mute it so furniture reads as material, not plastic. */
function gradeColor(input) {
  if (typeof input !== 'string' || !input.startsWith('#')) return input;
  if (colorCache.has(input)) return colorCache.get(input);
  const color = new THREE.Color(input);
  const hsl = { h: 0, s: 0, l: 0 };
  color.getHSL(hsl);
  const muted = new THREE.Color().setHSL(
    hsl.h,
    clamp(hsl.s * 0.08, 0, 0.08),
    clamp(hsl.l * 0.9, 0.16, 0.86),
  );
  const hex = `#${muted.getHexString()}`;
  colorCache.set(input, hex);
  return hex;
}

const SurfaceKindContext = createContext('painted');

const SURFACE_BY_SUBTYPE = {
  sofa: 'fabric',
  bed: 'fabric',
  chair: 'fabric',
  curtain: 'fabric',
  floor: 'rug',
  table: 'wood',
  desk: 'wood',
  wardrobe: 'wood',
  bookshelf: 'wood',
  tvunit: 'wood',
  door: 'wood',
  counter: 'stone',
  fridge: 'metal',
  stove: 'metal',
  sink: 'metal',
  bathtub: 'ceramic',
  toilet: 'ceramic',
  basin: 'ceramic',
  shower: 'ceramic',
  light: 'metal',
  vacuum: 'metal',
};

function surfaceMaterial(kind, color, overrides = {}) {
  const { roughness, metalness, emissive, emissiveIntensity } = overrides;
  const common = {
    color,
    emissive: emissive || '#000000',
    emissiveIntensity,
  };

  if (kind === 'fabric') {
    const maps = fabricMaps();
    return {
      ...common,
      ...maps,
      roughness: roughness ?? 0.9,
      metalness: metalness ?? 0.015,
      bumpScale: 0.012,
      envMapIntensity: 0.5,
    };
  }
  if (kind === 'wood') {
    const maps = woodFurnitureMaps();
    return {
      ...common,
      ...maps,
      roughness: roughness ?? 0.62,
      metalness: metalness ?? 0.03,
      bumpScale: 0.018,
      envMapIntensity: 0.7,
    };
  }
  if (kind === 'stone') {
    const maps = stoneMaps();
    return {
      ...common,
      ...maps,
      roughness: roughness ?? 0.3,
      metalness: metalness ?? 0.02,
      bumpScale: 0.008,
      envMapIntensity: 1.1,
    };
  }
  if (kind === 'metal') {
    return {
      ...common,
      roughness: roughness ?? 0.3,
      metalness: metalness ?? 0.72,
      envMapIntensity: 1.35,
    };
  }
  if (kind === 'ceramic') {
    return {
      ...common,
      roughness: roughness ?? 0.24,
      metalness: metalness ?? 0.04,
      envMapIntensity: 1.1,
    };
  }

  return {
    ...common,
    roughness: roughness ?? 0.7,
    metalness: metalness ?? 0.04,
    envMapIntensity: 0.65,
  };
}

function RBox({
  args,
  position = [0, 0, 0],
  rotation,
  color,
  radius = 0.03,
  roughness,
  metalness,
  castShadow = true,
  receiveShadow = true,
  emissive,
  emissiveIntensity = 0,
  surface,
}) {
  const inherited = useContext(SurfaceKindContext);
  const material = surfaceMaterial(surface || inherited, color, {
    roughness,
    metalness,
    emissive,
    emissiveIntensity,
  });

  return (
    <RoundedBox
      args={args}
      radius={Math.min(radius, Math.min(...args) * 0.4)}
      smoothness={3}
      position={position}
      rotation={rotation}
      castShadow={castShadow}
      receiveShadow={receiveShadow}
    >
      <meshStandardMaterial {...material} />
    </RoundedBox>
  );
}

function Legs({ width, depth, height, color = '#2a2a2a', size = 0.05 }) {
  const material = surfaceMaterial('wood', color, { roughness: 0.58, metalness: 0.04 });
  const x = width / 2 - size * 0.9;
  const z = depth / 2 - size * 0.9;
  return (
    <>
      {[
        [-x, -z],
        [x, -z],
        [-x, z],
        [x, z],
      ].map(([px, pz], index) => (
        <mesh key={index} position={[px, height / 2, pz]} castShadow>
          <boxGeometry args={[size, height, size]} />
          <meshStandardMaterial {...material} />
        </mesh>
      ))}
    </>
  );
}

function TaperedLegs({ width, depth, height, color = '#2a2a2a', size = 0.045 }) {
  const material = surfaceMaterial('wood', color, { roughness: 0.52, metalness: 0.06 });
  const x = width / 2 - size * 0.9;
  const z = depth / 2 - size * 0.9;
  return (
    <>
      {[
        [-x, -z],
        [x, -z],
        [-x, z],
        [x, z],
      ].map(([px, pz], index) => (
        <group key={index} position={[px, 0, pz]}>
          <mesh position={[0, height / 2, 0]} castShadow>
            <cylinderGeometry args={[size * 0.5, size * 0.34, height, 10]} />
            <meshStandardMaterial {...material} />
          </mesh>
          <mesh position={[0, 0.012, 0]} castShadow>
            <cylinderGeometry args={[size * 0.4, size * 0.4, 0.024, 10]} />
            <meshStandardMaterial color="#0f0f0f" metalness={0.55} roughness={0.3} />
          </mesh>
        </group>
      ))}
    </>
  );
}

function Sofa({ w, d, h, color }) {
  const width = m(w);
  const depth = m(d);
  const height = m(h);
  const seatHeight = 0.38;
  const backHeight = Math.max(0.45, height - seatHeight);
  const arm = 0.13;
  const cushions = width > 1.7 ? 3 : 2;
  const cushionWidth = (width - arm * 2 - 0.04) / cushions;

  return (
    <group>
      <Legs width={width * 0.9} depth={depth * 0.9} height={0.1} />
      <RBox
        args={[width, 0.24, depth]}
        position={[0, 0.22, 0]}
        color={color}
        radius={0.06}
        roughness={0.72}
      />
      {Array.from({ length: cushions }).map((_, index) => (
        <RBox
          key={index}
          args={[cushionWidth, 0.12, depth - 0.12]}
          position={[
            -width / 2 + arm + cushionWidth / 2 + index * (cushionWidth + 0.02),
            seatHeight,
            0.02,
          ]}
          color={color}
          radius={0.045}
          roughness={0.85}
        />
      ))}
      {Array.from({ length: cushions }).map((_, index) => (
        <mesh
          key={`seam-${index}`}
          position={[
            -width / 2 + arm + cushionWidth / 2 + index * (cushionWidth + 0.02),
            seatHeight + 0.065,
            depth / 2 - 0.07,
          ]}
        >
          <boxGeometry args={[cushionWidth - 0.035, 0.012, 0.016]} />
          <meshStandardMaterial color="#1f1f1f" roughness={0.9} />
        </mesh>
      ))}
      {Array.from({ length: cushions }).map((_, index) => (
        <RBox
          key={`back-${index}`}
          args={[cushionWidth * 0.92, backHeight * 0.62, 0.13]}
          position={[
            -width / 2 + arm + cushionWidth / 2 + index * (cushionWidth + 0.02),
            seatHeight + backHeight * 0.36,
            -depth / 2 + 0.18,
          ]}
          color="#bdbdbd"
          radius={0.055}
          roughness={0.95}
          surface="fabric"
        />
      ))}
      <RBox
        args={[width, backHeight, 0.16]}
        position={[0, seatHeight + backHeight / 2, -depth / 2 + 0.08]}
        color={color}
        radius={0.07}
        roughness={0.8}
      />
      <RBox
        args={[arm, seatHeight + 0.14, depth]}
        position={[-width / 2 + arm / 2, (seatHeight + 0.14) / 2 + 0.1, 0]}
        color={color}
        radius={0.05}
      />
      <RBox
        args={[arm, seatHeight + 0.14, depth]}
        position={[width / 2 - arm / 2, (seatHeight + 0.14) / 2 + 0.1, 0]}
        color={color}
        radius={0.05}
      />
      {[-1, 1].map((side) => (
        <RBox
          key={side}
          args={[0.28, 0.28, 0.1]}
          position={[side * (width / 2 - 0.35), 0.62, -depth / 2 + 0.28]}
          rotation={[0.12, side * 0.12, side * 0.16]}
          color={side === 1 ? '#f8fafc' : '#e2e8f0'}
          radius={0.04}
          roughness={0.9}
        />
      ))}
    </group>
  );
}

function Bed({ w, d, color }) {
  const width = m(w);
  const depth = m(d);
  const duvetColor = '#d4d4d4';

  return (
    <group>
      <Legs width={width * 0.95} depth={depth * 0.95} height={0.12} />
      <RBox args={[width, 0.22, depth]} position={[0, 0.22, 0]} color="#3a3a3a" radius={0.04} surface="wood" />
      <RBox
        args={[width - 0.08, 0.24, depth - 0.08]}
        position={[0, 0.43, 0]}
        color="#fafafa"
        radius={0.06}
        roughness={0.95}
      />
      <RBox
        args={[width - 0.02, 0.12, depth * 0.62]}
        position={[0, 0.56, depth * 0.17]}
        color={duvetColor}
        radius={0.05}
        roughness={0.95}
      />
      {[0, 1, 2].map((index) => (
        <mesh key={`fold-${index}`} position={[0, 0.625, depth * 0.12 + index * 0.12]}>
          <boxGeometry args={[width - 0.1, 0.012, 0.018]} />
          <meshStandardMaterial color="#b8b8b8" roughness={0.95} />
        </mesh>
      ))}
      <RBox
        args={[width - 0.06, 0.035, 0.42]}
        position={[0, 0.625, depth / 2 - 0.34]}
        color="#8a8a8a"
        radius={0.02}
        roughness={0.98}
        surface="fabric"
      />
      <RBox
        args={[0.42, 0.12, 0.28]}
        position={[-width / 2 + 0.38, 0.6, -depth / 2 + 0.36]}
        rotation={[0, 0.05, 0]}
        color="#ffffff"
        radius={0.06}
        roughness={0.95}
      />
      <RBox
        args={[0.42, 0.12, 0.28]}
        position={[width / 2 - 0.38, 0.6, -depth / 2 + 0.36]}
        rotation={[0, -0.05, 0]}
        color="#ffffff"
        radius={0.06}
        roughness={0.95}
      />
      {Array.from({ length: 6 }).map((_, index) => (
        <mesh
          key={`slat-${index}`}
          position={[
            -width / 2 + 0.16 + index * ((width - 0.32) / 5),
            0.55,
            -depth / 2 + 0.035,
          ]}
          castShadow
        >
          <boxGeometry args={[0.035, 0.78, 0.03]} />
          <meshStandardMaterial color="#1f1f1f" roughness={0.55} metalness={0.15} />
        </mesh>
      ))}
      <RBox
        args={[width + 0.04, 0.85, 0.1]}
        position={[0, 0.55, -depth / 2 - 0.01]}
        color={color || '#2a2a2a'}
        radius={0.05}
      />
    </group>
  );
}

function Table({ w, d, h, color }) {
  const width = m(w);
  const depth = m(d);
  const height = clamp(m(h), 0.7, 0.82);

  return (
    <group>
      <RBox args={[width, 0.06, depth]} position={[0, height, 0]} color={color} radius={0.02} />
      <TaperedLegs width={width} depth={depth} height={height} color="#2a2a2a" size={0.05} />
      <RBox
        args={[width - 0.08, 0.04, depth - 0.08]}
        position={[0, height - 0.07, 0]}
        color="#3a3a3a"
        radius={0.02}
      />
    </group>
  );
}

function Chair({ w, d, color }) {
  const width = m(w);
  const depth = m(d);

  return (
    <group>
      <TaperedLegs width={width * 0.9} depth={depth * 0.9} height={0.44} color="#3a3a3a" size={0.038} />
      <RBox args={[width, 0.06, depth]} position={[0, 0.46, 0]} color={color} radius={0.02} />
      <RBox
        args={[width - 0.04, 0.045, depth - 0.04]}
        position={[0, 0.505, 0]}
        color="#d4d4d4"
        radius={0.02}
        roughness={0.9}
        surface="fabric"
      />
      <RBox
        args={[width, 0.5, 0.06]}
        position={[0, 0.72, -depth / 2 + 0.03]}
        rotation={[-0.08, 0, 0]}
        color={color}
        radius={0.02}
      />
      <RBox
        args={[width - 0.06, 0.38, 0.035]}
        position={[0, 0.74, -depth / 2 + 0.065]}
        rotation={[-0.08, 0, 0]}
        color="#c4c4c4"
        radius={0.015}
        roughness={0.92}
        surface="fabric"
      />
    </group>
  );
}

function Wardrobe({ w, d, h, color }) {
  const width = m(w);
  const depth = m(d);
  const height = m(h);
  const doorWidth = width / 2 - 0.02;

  return (
    <group>
      <RBox args={[width, height, depth]} position={[0, height / 2, 0]} color={color} radius={0.03} />
      <RBox args={[width - 0.06, 0.06, depth - 0.03]} position={[0, 0.03, 0]} color="#1a1a1a" radius={0.01} />
      <RBox args={[width + 0.03, 0.045, depth + 0.02]} position={[0, height + 0.02, 0]} color="#1a1a1a" radius={0.01} />
      <mesh position={[0, height / 2, depth / 2 + 0.036]}>
        <boxGeometry args={[0.012, height - 0.1, 0.01]} />
        <meshStandardMaterial color="#0a0a0a" roughness={0.5} />
      </mesh>
      {[-1, 1].map((side) => (
        <group key={side}>
          <RBox
            args={[doorWidth, height - 0.08, 0.03]}
            position={[side * (width / 4), height / 2, depth / 2 + 0.02]}
            color={color}
            radius={0.015}
            roughness={0.45}
          />
          <mesh
            position={[side * 0.06, height / 2, depth / 2 + 0.06]}
            rotation={[Math.PI / 2, 0, 0]}
            castShadow
          >
            <cylinderGeometry args={[0.012, 0.012, 0.16, 10]} />
            <meshStandardMaterial color="#d4d4d4" metalness={0.7} roughness={0.25} />
          </mesh>
        </group>
      ))}
    </group>
  );
}

function TVUnit({ w, d, color }) {
  const width = m(w);
  const depth = m(d);

  return (
    <group>
      <Legs width={width * 0.9} depth={depth * 0.8} height={0.12} />
      <RBox args={[width, 0.42, depth]} position={[0, 0.32, 0]} color={color} radius={0.03} />
      {[-1, 1].map((side) => (
        <RBox
          key={side}
          args={[width / 2 - 0.04, 0.34, 0.02]}
          position={[side * width / 4, 0.32, depth / 2 + 0.01]}
          color="#1c1c1c"
          radius={0.01}
          roughness={0.45}
          surface="painted"
        />
      ))}
      <RBox args={[width + 0.03, 0.025, depth + 0.02]} position={[0, 0.545, 0]} color="#0f0f0f" radius={0.008} />
      {[-1, 1].map((side) => (
        <mesh key={`handle-${side}`} position={[side * width * 0.22, 0.36, depth / 2 + 0.035]}>
          <boxGeometry args={[0.12, 0.012, 0.012]} />
          <meshStandardMaterial color="#e5e5e5" metalness={0.85} roughness={0.18} />
        </mesh>
      ))}
    </group>
  );
}

function TV({ w, d }) {
  const width = m(w);
  const height = clamp(m(d) * 0.64, 0.55, 0.9);

  return (
    <group>
      <mesh position={[0, 1.18, 0]} castShadow>
        <boxGeometry args={[width, height, 0.055]} />
        <meshStandardMaterial color="#05070d" roughness={0.18} metalness={0.45} envMapIntensity={1.5} />
      </mesh>
      <mesh position={[0, 1.18, 0.032]}>
        <planeGeometry args={[width - 0.05, height - 0.05]} />
        <meshStandardMaterial
          color="#0a0a0a"
          emissive="#e5e5e5"
          emissiveIntensity={0.14}
          roughness={0.12}
          metalness={0.2}
          envMapIntensity={1.3}
        />
      </mesh>
      <mesh position={[0, 1.18 - height / 2 - 0.06, 0]}>
        <boxGeometry args={[0.1, 0.12, 0.1]} />
        <meshStandardMaterial color="#0f0f0f" />
      </mesh>
      <RBox args={[0.46, 0.03, 0.24]} position={[0, 0.78, 0]} color="#0f0f0f" radius={0.01} />
    </group>
  );
}

function Desk({ w, d, h, color }) {
  const width = m(w);
  const depth = m(d);
  const height = clamp(m(h), 0.72, 0.8);

  return (
    <group>
      <RBox args={[width, 0.05, depth]} position={[0, height, 0]} color={color} radius={0.02} />
      <Legs width={width} depth={depth} height={height} color="#2a2a2a" size={0.05} />
      <RBox
        args={[width * 0.42, 0.22, 0.05]}
        position={[width * 0.25, height - 0.16, depth / 2 - 0.04]}
        color="#3a3a3a"
        radius={0.02}
      />
      <mesh position={[-width * 0.18, height + 0.24, -0.02]} castShadow>
        <boxGeometry args={[0.46, 0.3, 0.03]} />
        <meshStandardMaterial color="#0f0f0f" roughness={0.3} />
      </mesh>
      <mesh position={[-width * 0.18, height + 0.1, -0.02]}>
        <cylinderGeometry args={[0.02, 0.02, 0.18, 8]} />
        <meshStandardMaterial color="#374151" />
      </mesh>
    </group>
  );
}

function Bookshelf({ w, d, h, color }) {
  const width = m(w);
  const depth = m(d);
  const height = m(h);

  return (
    <group>
      <RBox args={[width, height, depth]} position={[0, height / 2, 0]} color={color} radius={0.02} />
      {[0.28, 0.52, 0.76].map((ratio) => (
        <RBox
          key={ratio}
          args={[width - 0.06, 0.025, depth - 0.05]}
          position={[0, height * ratio, 0]}
          color="#4a4a4a"
          radius={0.005}
        />
      ))}
      {[
        [0.16, 0.18, '#f59e0b'],
        [0.1, 0.2, '#ef4444'],
        [0.08, 0.16, '#3b82f6'],
        [0.14, 0.17, '#10b981'],
        [0.09, 0.19, '#d4d4d4'],
      ].map(([, bookHeight, bookColor], index) => (
        <mesh
          key={index}
          position={[-width / 2 + 0.08 + index * 0.09, height * 0.28 + bookHeight / 2, depth / 2 - 0.08]}
          castShadow
        >
          <boxGeometry args={[0.06, bookHeight, 0.14]} />
          <meshStandardMaterial color={bookColor} roughness={0.85} />
        </mesh>
      ))}
    </group>
  );
}

function Door({ w, h, color }) {
  const width = m(w);
  const height = m(h);

  return (
    <group>
      <RBox args={[width, height, 0.05]} position={[0, height / 2, 0]} color={color} radius={0.01} roughness={0.55} />
      <RBox args={[width + 0.08, 0.07, 0.09]} position={[0, height + 0.02, 0]} color="#3a3a3a" radius={0.01} />
      <mesh position={[width / 2 - 0.12, height * 0.52, 0.05]} castShadow>
        <sphereGeometry args={[0.035, 12, 12]} />
        <meshStandardMaterial color="#d4a373" metalness={0.75} roughness={0.2} />
      </mesh>
    </group>
  );
}

function Window({ w, h }) {
  const width = m(w);
  const height = m(h);

  return (
    <group>
      <mesh position={[0, height / 2, 0]}>
        <boxGeometry args={[width, height, 0.035]} />
        <meshStandardMaterial
          color="#e5e5e5"
          transparent
          opacity={0.3}
          roughness={0.04}
          metalness={0.1}
          envMapIntensity={1.8}
        />
      </mesh>
      <RBox args={[width + 0.06, 0.06, 0.09]} position={[0, height + 0.01, 0]} color="#a3a3a3" radius={0.01} />
      <RBox args={[width + 0.06, 0.06, 0.09]} position={[0, -0.01, 0]} color="#a3a3a3" radius={0.01} />
      <mesh position={[0, height / 2, 0]}>
        <boxGeometry args={[0.035, height, 0.05]} />
        <meshStandardMaterial color="#d4d4d4" metalness={0.4} roughness={0.35} />
      </mesh>
    </group>
  );
}

function Bathtub({ w, d, h }) {
  const width = m(w);
  const depth = m(d);
  const height = clamp(m(h), 0.4, 0.65);

  return (
    <group>
      <RBox args={[width, height, depth]} position={[0, height / 2, 0]} color="#e5e5e5" radius={0.07} roughness={0.25} />
      <RBox
        args={[width - 0.12, height - 0.12, depth - 0.12]}
        position={[0, height / 2 + 0.06, 0]}
        color="#fafafa"
        radius={0.05}
        roughness={0.15}
      />
      <mesh position={[0, height - 0.04, 0]}>
        <boxGeometry args={[width - 0.16, 0.02, depth - 0.16]} />
        <meshStandardMaterial color="#d4d4d4" transparent opacity={0.55} roughness={0.1} />
      </mesh>
      <mesh position={[width / 2 - 0.14, height + 0.16, depth / 2 - 0.12]}>
        <cylinderGeometry args={[0.018, 0.018, 0.3, 10]} />
        <meshStandardMaterial color="#d4d4d4" metalness={0.8} roughness={0.2} />
      </mesh>
    </group>
  );
}

function Toilet({ w, d }) {
  const width = m(w);
  const depth = m(d);

  return (
    <group>
      <mesh position={[0, 0.18, 0.04]} castShadow>
        <cylinderGeometry args={[width / 2, width / 2.4, 0.36, 18]} />
        <meshStandardMaterial color="#fafafa" roughness={0.3} />
      </mesh>
      <RBox
        args={[width, 0.48, depth * 0.32]}
        position={[0, 0.24, -depth / 2 + 0.1]}
        color="#fafafa"
        radius={0.04}
      />
      <RBox
        args={[width * 0.86, 0.06, depth * 0.62]}
        position={[0, 0.38, 0.05]}
        color="#ffffff"
        radius={0.05}
        roughness={0.35}
      />
    </group>
  );
}

function Basin({ w, d, h }) {
  const width = m(w);
  const depth = m(d);
  const height = clamp(m(h), 0.78, 0.9);

  return (
    <group>
      <RBox args={[width, height * 0.72, depth]} position={[0, height * 0.36, 0]} color="#e5e5e5" radius={0.03} />
      <RBox
        args={[width - 0.04, 0.12, depth - 0.04]}
        position={[0, height * 0.78, 0]}
        color="#fafafa"
        radius={0.04}
        roughness={0.2}
      />
      <mesh position={[0, height * 0.86, 0]}>
        <cylinderGeometry args={[width * 0.3, width * 0.24, 0.1, 18]} />
        <meshStandardMaterial color="#ffffff" roughness={0.15} />
      </mesh>
      <mesh position={[0, height * 0.94, -depth * 0.28]}>
        <cylinderGeometry args={[0.015, 0.015, 0.24, 10]} />
        <meshStandardMaterial color="#d4d4d4" metalness={0.8} roughness={0.2} />
      </mesh>
    </group>
  );
}

function Shower({ w, d }) {
  const width = m(w);
  const depth = m(d);

  return (
    <group>
      <RBox args={[width, 0.12, depth]} position={[0, 0.06, 0]} color="#d4d4d4" radius={0.02} roughness={0.3} />
      <mesh position={[-width / 2 + 0.03, 1.1, 0]}>
        <boxGeometry args={[0.02, 2.15, depth]} />
        <meshStandardMaterial color="#e5e5e5" transparent opacity={0.25} roughness={0.05} />
      </mesh>
      <mesh position={[0, 1.1, -depth / 2 + 0.03]}>
        <boxGeometry args={[width, 2.15, 0.02]} />
        <meshStandardMaterial color="#e5e5e5" transparent opacity={0.25} roughness={0.05} />
      </mesh>
      <mesh position={[0, 2.2, -depth / 2 + 0.12]} rotation={[Math.PI / 2, 0, 0]}>
        <cylinderGeometry args={[0.14, 0.14, 0.04, 18]} />
        <meshStandardMaterial color="#e5e5e5" metalness={0.6} roughness={0.25} />
      </mesh>
    </group>
  );
}

function Counter({ w, d, h, color }) {
  const width = m(w);
  const depth = m(d);
  const height = clamp(m(h), 0.82, 0.95);

  return (
    <group>
      <RBox args={[width, height - 0.08, depth]} position={[0, (height - 0.08) / 2, 0]} color={color} radius={0.02} surface="wood" />
      <RBox args={[width + 0.04, 0.07, depth + 0.04]} position={[0, height, 0]} color="#e8e4dd" radius={0.02} roughness={0.24} surface="stone" />
      {[-1, 0, 1].map((side) => (
        <RBox
          key={side}
          args={[width / 3 - 0.04, height - 0.24, 0.02]}
          position={[side * width / 3, (height - 0.08) / 2, depth / 2 + 0.01]}
          color="#3a3a3a"
          radius={0.01}
          surface="painted"
        />
      ))}
      {[-1, 0, 1].map((side) => (
        <mesh key={`handle-${side}`} position={[side * width / 3, height - 0.24, depth / 2 + 0.035]}>
          <boxGeometry args={[0.12, 0.012, 0.012]} />
          <meshStandardMaterial color="#e5e5e5" metalness={0.85} roughness={0.18} />
        </mesh>
      ))}
    </group>
  );
}

function Fridge({ w, d, h, color }) {
  const width = m(w);
  const depth = m(d);
  const height = m(h);

  return (
    <group>
      <RBox args={[width, height, depth]} position={[0, height / 2, 0]} color={color} radius={0.04} roughness={0.3} metalness={0.65} />
      <RBox
        args={[width - 0.02, height * 0.62, 0.02]}
        position={[0, height * 0.69, depth / 2 + 0.01]}
        color="#f1f5f9"
        radius={0.01}
        surface="painted"
      />
      <RBox
        args={[width - 0.02, height * 0.32, 0.02]}
        position={[0, height * 0.17, depth / 2 + 0.01]}
        color="#f1f5f9"
        radius={0.01}
        surface="painted"
      />
      {[0.4, 0.82].map((ratio) => (
        <mesh key={ratio} position={[width / 2 - 0.09, height * ratio, depth / 2 + 0.05]} castShadow>
          <boxGeometry args={[0.025, 0.3, 0.04]} />
          <meshStandardMaterial color="#a3a3a3" metalness={0.8} roughness={0.2} />
        </mesh>
      ))}
      <mesh position={[0, height - 0.12, depth / 2 + 0.03]}>
        <boxGeometry args={[width * 0.4, 0.05, 0.01]} />
        <meshStandardMaterial color="#0ea5e9" emissive="#e5e5e5" emissiveIntensity={0.7} />
      </mesh>
    </group>
  );
}

function Stove({ w, d, h }) {
  const width = m(w);
  const depth = m(d);
  const height = clamp(m(h), 0.82, 0.95);

  return (
    <group>
      <RBox args={[width, height - 0.04, depth]} position={[0, (height - 0.04) / 2, 0]} color="#1c1c1c" radius={0.02} />
      <mesh position={[0, height, 0]}>
        <boxGeometry args={[width, 0.03, depth]} />
        <meshStandardMaterial color="#0f0f0f" roughness={0.3} />
      </mesh>
      {[
        [-0.25, -0.18],
        [0.25, -0.18],
        [-0.25, 0.18],
        [0.25, 0.18],
      ].map(([x, z], index) => (
        <mesh key={index} position={[x * width, height + 0.025, z * depth]}>
          <cylinderGeometry args={[0.09, 0.09, 0.02, 20]} />
          <meshStandardMaterial color="#333333" metalness={0.6} roughness={0.3} />
        </mesh>
      ))}
      <RBox args={[width * 0.8, 0.26, 0.03]} position={[0, height * 0.55, depth / 2 + 0.01]} color="#0b1220" radius={0.01} />
    </group>
  );
}

function Sink({ w, d, h }) {
  const width = m(w);
  const depth = m(d);
  const height = clamp(m(h), 0.82, 0.95);

  return (
    <group>
      <RBox args={[width, height - 0.04, depth]} position={[0, (height - 0.04) / 2, 0]} color="#9ca3af" radius={0.02} surface="metal" />
      <RBox args={[width + 0.02, 0.06, depth + 0.02]} position={[0, height, 0]} color="#e8e4dd" radius={0.01} surface="stone" />
      <mesh position={[0, height - 0.06, 0]}>
        <boxGeometry args={[width * 0.66, 0.12, depth * 0.62]} />
        <meshStandardMaterial color="#737373" metalness={0.7} roughness={0.25} envMapIntensity={1.4} />
      </mesh>
      <mesh position={[0, height + 0.16, -depth * 0.26]}>
        <cylinderGeometry args={[0.016, 0.016, 0.34, 10]} />
        <meshStandardMaterial color="#d4d4d4" metalness={0.85} roughness={0.15} envMapIntensity={1.6} />
      </mesh>
    </group>
  );
}

function Floor({ w, d, color }) {
  const maps = useMemo(() => rugMaps(2), []);
  return (
    <mesh position={[0, 0.008, 0]} receiveShadow>
      <boxGeometry args={[m(w), 0.015, m(d)]} />
      <meshStandardMaterial
        color={color}
        {...maps}
        bumpScale={0.03}
        roughness={0.96}
        metalness={0.01}
        envMapIntensity={0.35}
      />
    </mesh>
  );
}

function Planter({ w, h, color }) {
  const size = m(Math.min(w, 60));
  const height = clamp(m(h), 0.3, 0.9);

  return (
    <group>
      <mesh position={[0, height * 0.3, 0]} castShadow>
        <cylinderGeometry args={[size * 0.55, size * 0.42, height * 0.6, 18]} />
        <meshStandardMaterial color="#8a6046" roughness={0.8} />
      </mesh>
      {[
        [0, 0.7, 0, 0.42],
        [-0.18, 0.82, 0.08, 0.3],
        [0.2, 0.78, -0.06, 0.28],
        [0.02, 0.95, 0.02, 0.24],
      ].map(([x, y, z, scale], index) => (
        <mesh
          key={index}
          position={[x * size, height * y, z * size]}
          rotation={[0, index, 0.2]}
          castShadow
        >
          <sphereGeometry args={[scale * size, 10, 10]} />
          <meshStandardMaterial color={color || '#4d5a4d'} roughness={0.9} />
        </mesh>
      ))}
    </group>
  );
}

function AC({ w, d, h, color }) {
  const width = m(w);
  const depth = m(d);
  const height = m(h);

  if (height >= 1.2) {
    const baseH = 0.06;
    const bodyH = Math.max(height - baseH, 1.2);
    const front = depth / 2;
    return (
      <group>
        <RBox
          args={[width * 0.98, baseH, depth * 0.98]}
          position={[0, baseH / 2, 0]}
          color="#9aa4b2"
          radius={0.02}
          roughness={0.5}
        />
        <RBox
          args={[width, bodyH, depth]}
          position={[0, baseH + bodyH / 2, 0]}
          color={color || '#e2e8f0'}
          radius={0.05}
          roughness={0.28}
          metalness={0.08}
        />
        <mesh position={[0, baseH + bodyH + 0.004, 0]}>
          <boxGeometry args={[width * 0.74, 0.008, depth * 0.64]} />
          <meshStandardMaterial color="#bcc6d1" roughness={0.4} metalness={0.2} />
        </mesh>
        <RBox
          args={[width * 0.9, bodyH * 0.74, 0.02]}
          position={[0, baseH + bodyH * 0.44, front + 0.006]}
          color="#f8fafc"
          radius={0.02}
          roughness={0.22}
        />
        <mesh position={[0, baseH + bodyH * 0.9, front + 0.02]}>
          <boxGeometry args={[width * 0.84, bodyH * 0.13, 0.014]} />
          <meshStandardMaterial color="#b8c2cc" roughness={0.42} metalness={0.3} />
        </mesh>
        {[-0.28, 0, 0.28].map((ratio) => (
          <mesh
            key={ratio}
            position={[width * ratio, baseH + bodyH * 0.9, front + 0.03]}
          >
            <boxGeometry args={[0.012, bodyH * 0.11, 0.008]} />
            <meshStandardMaterial color="#8e99a6" roughness={0.45} />
          </mesh>
        ))}
        <mesh position={[0, baseH + bodyH * 0.69, front + 0.02]}>
          <boxGeometry args={[width * 0.34, 0.05, 0.012]} />
          <meshStandardMaterial color="#0f172a" emissive="#38bdf8" emissiveIntensity={0.9} />
        </mesh>
        {[0, 1, 2].map((index) => (
          <mesh
            key={index}
            position={[0, baseH + bodyH * (0.3 - index * 0.07), front + 0.02]}
            rotation={[0.4, 0, 0]}
          >
            <boxGeometry args={[width * 0.72, 0.012, 0.05]} />
            <meshStandardMaterial color="#dbe3ea" roughness={0.35} />
          </mesh>
        ))}
      </group>
    );
  }

  return (
    <group>
      <RBox args={[width, 0.3, depth]} position={[0, 2.2, 0]} color={color || '#e2e8f0'} radius={0.06} roughness={0.35} />
      <mesh position={[0, 2.08, depth / 2 + 0.012]}>
        <boxGeometry args={[width - 0.1, 0.12, 0.015]} />
        <meshStandardMaterial color="#d4d4d4" roughness={0.5} />
      </mesh>
      <mesh position={[width * 0.3, 2.2, depth / 2 + 0.02]}>
        <boxGeometry args={[0.18, 0.05, 0.01]} />
        <meshStandardMaterial color="#e5e5e5" emissive="#e5e5e5" emissiveIntensity={0.8} />
      </mesh>
      <mesh position={[0, 2.08, depth / 2 + 0.03]} rotation={[0.25, 0, 0]}>
        <boxGeometry args={[width - 0.12, 0.02, 0.14]} />
        <meshStandardMaterial color="#e5e5e5" roughness={0.4} />
      </mesh>
    </group>
  );
}

function CeilingLight({ w, d, color }) {
  const size = Math.max(m(w), m(d), 0.32);
  return (
    <group>
      <mesh position={[0, 2.94, 0]}>
        <cylinderGeometry args={[0.07, 0.07, 0.04, 16]} />
        <meshStandardMaterial color="#d4d4d4" metalness={0.4} roughness={0.4} />
      </mesh>
      <mesh position={[0, 2.7, 0]}>
        <cylinderGeometry args={[0.012, 0.012, 0.48, 8]} />
        <meshStandardMaterial color="#a3a3a3" metalness={0.6} roughness={0.3} />
      </mesh>
      <mesh position={[0, 2.4, 0]} castShadow>
        <coneGeometry args={[size * 0.62, 0.28, 24, 1, true]} />
        <meshStandardMaterial color={color || '#fde68a'} side={2} roughness={0.5} metalness={0.1} />
      </mesh>
      <mesh position={[0, 2.31, 0]}>
        <sphereGeometry args={[size * 0.24, 18, 18]} />
        <meshStandardMaterial color="#fff7ed" emissive="#ffffff" emissiveIntensity={1.8} />
      </mesh>
    </group>
  );
}

function Curtain({ w, d, color, obj }) {
  const device = useDeviceStore((state) => state.byObjectId[obj.id]);
  const opening = Number(device?.state?.opening ?? 0);
  const width = m(w);
  const depth = m(d);
  const closedRatio = 1 - clamp(opening, 0, 100) / 100;
  const panelWidth = Math.max(0.04, (width / 2) * (0.18 + closedRatio * 0.82));
  const panelHeight = 2.45;
  const spread = width / 2 - panelWidth / 2;
  const maps = useMemo(() => fabricMaps(), []);

  const panels = [-1, 1].map((side) => (
    <group key={side}>
      {[0, 1, 2, 3].map((fold) => (
        <mesh
          key={fold}
          position={[
            side * spread + (fold - 1.5) * (panelWidth / 4) * side * 0.6,
            1.32,
            depth / 2 + 0.03 + (fold % 2) * 0.012,
          ]}
          castShadow
        >
          <boxGeometry args={[panelWidth / 4.4, panelHeight, 0.035]} />
          <meshStandardMaterial
            color={color || '#e2e8f0'}
            {...maps}
            bumpScale={0.018}
            roughness={0.94}
            metalness={0.01}
            envMapIntensity={0.4}
          />
        </mesh>
      ))}
    </group>
  ));

  return (
    <group>
      <mesh position={[0, 2.6, 0]} rotation={[0, 0, Math.PI / 2]} castShadow>
        <cylinderGeometry args={[0.018, 0.018, width + 0.1, 10]} />
        <meshStandardMaterial color="#a3a3a3" metalness={0.6} roughness={0.3} envMapIntensity={1.4} />
      </mesh>
      {panels}
    </group>
  );
}

function Dehumidifier({ w, d, h, color }) {
  const width = m(w);
  const depth = m(d);
  const height = clamp(m(h), 0.45, 0.75);

  return (
    <group>
      <RBox args={[width, height, depth]} position={[0, height / 2 + 0.04, 0]} color={color || '#e2e8f0'} radius={0.05} />
      {[0.52, 0.6, 0.68, 0.76].map((ratio, index) => (
        <mesh key={index} position={[0, height * ratio, depth / 2 + 0.02]}>
          <boxGeometry args={[width * 0.62, 0.018, 0.012]} />
          <meshStandardMaterial color="#a3a3a3" roughness={0.6} />
        </mesh>
      ))}
      <mesh position={[0, height * 0.28, depth / 2 + 0.02]}>
        <boxGeometry args={[width * 0.5, height * 0.24, 0.012]} />
        <meshStandardMaterial color="#d4d4d4" transparent opacity={0.55} roughness={0.15} />
      </mesh>
      <mesh position={[0, height + 0.04, 0]}>
        <cylinderGeometry args={[width * 0.16, width * 0.16, 0.02, 16]} />
        <meshStandardMaterial color="#0ea5e9" emissive="#e5e5e5" emissiveIntensity={0.6} />
      </mesh>
      {[-1, 1].map((side) => (
        <mesh key={side} position={[side * width * 0.32, 0.04, depth * 0.18]} rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.035, 0.035, 0.03, 12]} />
          <meshStandardMaterial color="#475569" roughness={0.7} />
        </mesh>
      ))}
    </group>
  );
}

function Humidifier({ w, d, h, color }) {
  const width = m(w);
  const height = clamp(m(h), 0.35, 0.65);

  return (
    <group>
      <RBox args={[width, height, m(d)]} position={[0, height / 2, 0]} color={color || '#bae6fd'} radius={0.05} />
      <mesh position={[0, height + 0.06, 0]}>
        <cylinderGeometry args={[0.05, 0.08, 0.12, 16]} />
        <meshStandardMaterial color="#e5e5e5" roughness={0.5} />
      </mesh>
      <mesh position={[0, height + 0.2, 0]}>
        <sphereGeometry args={[0.04, 12, 12]} />
        <meshStandardMaterial color="#ffffff" transparent opacity={0.65} />
      </mesh>
    </group>
  );
}

function Socket() {
  return (
    <group>
      <RBox args={[0.1, 0.14, 0.02]} position={[0, 0.3, 0]} color="#fafafa" radius={0.01} roughness={0.4} />
      <mesh position={[0, 0.3, 0.015]}>
        <circleGeometry args={[0.012, 12]} />
        <meshStandardMaterial color="#0f0f0f" />
      </mesh>
      <mesh position={[0, 0.3, 0.015]}>
        <circleGeometry args={[0.012, 12]} />
        <meshStandardMaterial color="#0f0f0f" />
      </mesh>
    </group>
  );
}

function Sensor() {
  return (
    <group>
      <mesh position={[0, 1.45, 0]} rotation={[Math.PI / 2, 0, 0]} castShadow>
        <cylinderGeometry args={[0.06, 0.06, 0.035, 20]} />
        <meshStandardMaterial color="#fafafa" roughness={0.35} />
      </mesh>
      <mesh position={[0, 1.45, 0.02]}>
        <circleGeometry args={[0.012, 12]} />
        <meshStandardMaterial color="#22c55e" emissive="#22c55e" emissiveIntensity={1.4} />
      </mesh>
    </group>
  );
}

function Vacuum({ w, d, h, color, obj }) {
  const device = useDeviceStore((state) => (obj?.id ? state.byObjectId[obj.id] : undefined));
  const status = device?.state?.status || 'idle';
  const active = status === 'cleaning' || status === 'returning';
  const width = Math.max(0.2, m(w) || 0.35);
  const depth = Math.max(0.2, m(d) || 0.35);
  const radius = Math.min(width, depth) / 2;
  const height = clamp(m(h) || 0.1, 0.06, 0.16);
  // 深色机身在暗色俯视场景里几乎看不见：亮度过低时提亮到中性灰
  const rgb = color && color.startsWith('#') ? parseInt(color.slice(1, 7), 16) : null;
  const luminance =
    rgb === null
      ? 0
      : 0.2126 * ((rgb >> 16) & 255) + 0.7152 * ((rgb >> 8) & 255) + 0.0722 * (rgb & 255);
  const baseColor = rgb !== null && luminance < 70 ? '#64748b' : color || '#475569';

  return (
    <group>
      <mesh position={[0, height / 2, 0]} castShadow receiveShadow>
        <cylinderGeometry args={[radius, radius, height, 32]} />
        <meshStandardMaterial color={baseColor} roughness={0.42} metalness={0.35} />
      </mesh>
      <mesh position={[0, height + 0.006, 0]} castShadow>
        <cylinderGeometry args={[radius * 0.78, radius * 0.82, 0.014, 28]} />
        <meshStandardMaterial color="#334155" roughness={0.35} metalness={0.5} />
      </mesh>
      <mesh position={[0, height + 0.035, 0]}>
        <cylinderGeometry args={[radius * 0.22, radius * 0.26, 0.04, 20]} />
        <meshStandardMaterial color="#0f172a" roughness={0.3} metalness={0.6} />
      </mesh>
      <mesh position={[0, height + 0.058, 0]}>
        <cylinderGeometry args={[radius * 0.1, radius * 0.1, 0.012, 16]} />
        <meshStandardMaterial color="#1e293b" roughness={0.25} metalness={0.7} />
      </mesh>
      <mesh position={[0, height * 0.62, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[radius * 0.9, 0.008, 8, 32]} />
        <meshStandardMaterial
          color={active ? '#34d399' : status === 'paused' ? '#facc15' : '#64748b'}
          emissive={active ? '#10b981' : status === 'paused' ? '#eab308' : '#0f172a'}
          emissiveIntensity={active || status === 'paused' ? 1.3 : 0.15}
        />
      </mesh>
      {[0, Math.PI].map((angle, index) => (
        <mesh
          key={index}
          position={[
            Math.cos(angle) * radius * 0.62,
            height + 0.02,
            Math.sin(angle) * radius * 0.62,
          ]}
        >
          <cylinderGeometry args={[radius * 0.16, radius * 0.16, 0.02, 16]} />
          <meshStandardMaterial color="#475569" roughness={0.55} metalness={0.3} />
        </mesh>
      ))}
      <mesh position={[0, height * 0.4, radius + 0.008]}>
        <boxGeometry args={[radius * 0.9, height * 0.36, 0.02]} />
        <meshStandardMaterial color="#111827" roughness={0.7} />
      </mesh>
    </group>
  );
}

function Generic({ w, d, h, color }) {
  const width = m(w);
  const depth = m(d);
  const height = Math.max(0.08, m(h));
  return (
    <RBox
      args={[width, height, depth]}
      position={[0, height / 2, 0]}
      color={color}
      radius={0.04}
      roughness={0.55}
    />
  );
}

const MODELS = {
  sofa: Sofa,
  bed: Bed,
  table: Table,
  chair: Chair,
  wardrobe: Wardrobe,
  tvunit: TVUnit,
  tv: TV,
  desk: Desk,
  bookshelf: Bookshelf,
  door: Door,
  window: Window,
  bathtub: Bathtub,
  toilet: Toilet,
  basin: Basin,
  shower: Shower,
  counter: Counter,
  fridge: Fridge,
  stove: Stove,
  sink: Sink,
  floor: Floor,
  planter: Planter,
  ac: AC,
  light: CeilingLight,
  curtain: Curtain,
  dehumidifier: Dehumidifier,
  humidifier: Humidifier,
  socket: Socket,
  sensor: Sensor,
  vacuum: Vacuum,
};

export default function FurnitureModel3D({ obj }) {
  const Model = MODELS[obj.subType] || Generic;
  const surface = SURFACE_BY_SUBTYPE[obj.subType] || 'painted';
  return (
    <SurfaceKindContext.Provider value={surface}>
      <Model
        w={obj.width || 100}
        d={obj.height || 100}
        h={obj.depth || 80}
        color={obj.color ? gradeColor(obj.color) : obj.color}
        obj={obj}
      />
    </SurfaceKindContext.Provider>
  );
}
