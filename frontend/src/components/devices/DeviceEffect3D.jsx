import React from 'react';

import { useDeviceStore } from '../../store/useDeviceStore';

export default function DeviceEffect3D({ obj }) {
  const device = useDeviceStore((state) => state.byObjectId[obj.id]);
  if (!device) return null;

  const state = device.state || {};
  const active = Boolean(state.power) || Number(state.opening) > 0;
  const ledColor = !device.online ? '#ef4444' : active ? '#22c55e' : '#64748b';

  return (
    <group>
      <mesh position={[0, 0.06, (obj.height || 100) / 200]}>
        <sphereGeometry args={[0.06, 12, 12]} />
        <meshStandardMaterial color={ledColor} emissive={ledColor} emissiveIntensity={active ? 1.6 : 0.2} />
      </mesh>

      {device.typeKey === 'light' && state.power && (
        <>
          <pointLight
            position={[0, 0.55, 0]}
            color="#ffd9a0"
            intensity={0.35 + (Number(state.brightness) || 60) / 90}
            distance={7}
            decay={2}
            castShadow={false}
          />
          <mesh position={[0, 0.16, 0]}>
            <sphereGeometry args={[0.16, 16, 16]} />
            <meshStandardMaterial
              color="#fde68a"
              emissive="#fbbf24"
              emissiveIntensity={0.6 + (Number(state.brightness) || 60) / 120}
              transparent
              opacity={0.92}
            />
          </mesh>
        </>
      )}

      {device.typeKey === 'ac' && state.power && (
        <mesh position={[0, 0.9, (obj.height || 30) / 200 + 0.02]}>
          <boxGeometry args={[(obj.width || 90) / 100 - 0.05, 0.1, 0.012]} />
          <meshStandardMaterial color="#38bdf8" emissive="#0ea5e9" emissiveIntensity={1.1} />
        </mesh>
      )}

      {device.typeKey === 'curtain' && (
        <mesh position={[0, 1.1, (obj.height || 10) / 200 + 0.03]}>
          <planeGeometry args={[(obj.width || 120) / 100, 2.0]} />
          <meshStandardMaterial
            color="#bae6fd"
            transparent
            opacity={0.18 + (Number(state.opening) || 0) / 260}
          />
        </mesh>
      )}

      {device.typeKey === 'dehumidifier' && state.power && (
        <mesh position={[0, 0.75, 0]}>
          <boxGeometry args={[0.03, 0.03, 0.03]} />
          <meshStandardMaterial color="#22d3ee" emissive="#22d3ee" emissiveIntensity={2} />
        </mesh>
      )}
    </group>
  );
}
