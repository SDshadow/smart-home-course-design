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
      <color attach="background" args={['#1a120b']} />
      <Lightformer
        form="rect"
        intensity={5}
        color="#ffb066"
        position={[6, 5, 6]}
        scale={[10, 6, 1]}
        target={[0, 1, 0]}
      />
      <Lightformer
        form="rect"
        intensity={2.4}
        color="#ffd9ad"
        position={[-6, 4, 3]}
        scale={[8, 4, 1]}
        target={[0, 1, 0]}
      />
      <Lightformer
        form="ring"
        intensity={1.8}
        color="#7f9dff"
        position={[-5, 3, -6]}
        scale={5}
        target={[0, 1, 0]}
      />
      <Lightformer
        form="rect"
        intensity={1.6}
        color="#fff1dc"
        position={[0, 8, 0]}
        scale={[12, 12, 1]}
        target={[0, 0, 0]}
      />
      <Lightformer
        form="rect"
        intensity={1.2}
        color="#5a3a22"
        position={[0, -4, 0]}
        scale={[14, 14, 1]}
        target={[0, 1, 0]}
      />
    </Environment>
  );
}
