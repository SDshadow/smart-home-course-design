import React from 'react';

import { useDeviceStore } from '../../store/useDeviceStore';
import { useUIStore } from '../../store/useUIStore';
import { getObjectBounds3D } from '../canvas/furnitureBounds3D';

export default function DeviceEffect3D({ obj }) {
  const device = useDeviceStore((state) => state.byObjectId[obj.id]);
  const lowQuality = useUIStore((state) => state.renderQuality) === 'low';
  if (!device) return null;

  const state = device.state || {};
  const active = Boolean(state.power) || Number(state.opening) > 0;
  const ledColor = !device.online ? '#f87171' : active ? '#f5f5f5' : '#737373';
  const bounds = getObjectBounds3D(obj);
  const ledY = obj.subType === 'curtain' ? 2.56 : bounds.y + bounds.height / 2 + 0.04;
  const floorAc = obj.subType === 'ac' && (obj.depth || 0) >= 120;

  return (
    <group>
      <mesh position={[0, ledY, 0]}>
        <sphereGeometry args={[0.045, 12, 12]} />
        <meshStandardMaterial
          color={ledColor}
          emissive={ledColor}
          emissiveIntensity={active ? 1.5 : 0.25}
        />
      </mesh>

      {device.typeKey === 'light' && state.power && !lowQuality && (
        <pointLight
          position={[0, 2.28, 0]}
          color="#ffffff"
          intensity={2 + (Number.isFinite(Number(state.brightness)) ? Number(state.brightness) : 60) * 0.03}
          distance={6}
          decay={2}
          castShadow={false}
        />
      )}

      {device.typeKey === 'ac' && state.power && (
        <mesh
          position={[
            0,
            floorAc ? bounds.y + bounds.height / 2 - 0.14 : 2.2,
            (obj.height || (floorAc ? 55 : 30)) / 200 + 0.035,
          ]}
        >
          <boxGeometry args={[(obj.width || 90) / 100 - 0.12, 0.035, 0.012]} />
          <meshStandardMaterial color="#38bdf8" emissive="#0ea5e9" emissiveIntensity={1.4} />
        </mesh>
      )}

      {device.typeKey === 'tv' && state.power && !lowQuality && (
        <pointLight position={[0, 1.2, 0.4]} color="#d4d4d4" intensity={2.4} distance={4} decay={2} />
      )}

      {device.typeKey === 'dehumidifier' && state.power && (
        <mesh position={[0, 0.72, 0.22]}>
          <boxGeometry args={[0.08, 0.02, 0.012]} />
          <meshStandardMaterial color="#e5e5e5" emissive="#e5e5e5" emissiveIntensity={1.8} />
        </mesh>
      )}

      {device.typeKey === 'humidifier' && state.power && (
        <mesh position={[0, 0.78, 0]}>
          <sphereGeometry args={[0.05, 10, 10]} />
          <meshStandardMaterial color="#e0f2fe" transparent opacity={0.55} />
        </mesh>
      )}
    </group>
  );
}



