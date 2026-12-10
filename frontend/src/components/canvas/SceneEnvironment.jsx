import { Environment, Lightformer } from '@react-three/drei';

/**
 * Warm dusk IBL generated from lightformers at runtime.
 * No HDR asset or network request; reflections stay warm and match the key light.
 */
export default function SceneEnvironment({ intensity = 0.65 }) {
  return (
    <Environment
      resolution={256}
      frames={1}
      background={false}
      environmentIntensity={intensity}
    >
      <color attach="background" args={['#101010']} />
      <Lightformer
        form="rect"
        intensity={5}
        color="#ffffff"
        position={[6, 5, 6]}
        scale={[10, 6, 1]}
        target={[0, 1, 0]}
      />
      <Lightformer
        form="rect"
        intensity={2.4}
        color="#e5e5e5"
        position={[-6, 4, 3]}
        scale={[8, 4, 1]}
        target={[0, 1, 0]}
      />
      <Lightformer
        form="ring"
        intensity={1.8}
        color="#a3a3a3"
        position={[-5, 3, -6]}
        scale={5}
        target={[0, 1, 0]}
      />
      <Lightformer
        form="rect"
        intensity={1.6}
        color="#f5f5f5"
        position={[0, 8, 0]}
        scale={[12, 12, 1]}
        target={[0, 0, 0]}
      />
      <Lightformer
        form="rect"
        intensity={1.2}
        color="#333333"
        position={[0, -4, 0]}
        scale={[14, 14, 1]}
        target={[0, 1, 0]}
      />
    </Environment>
  );
}
