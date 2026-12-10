import { Bloom, EffectComposer, N8AO, Vignette } from '@react-three/postprocessing';
import { BlendFunction } from 'postprocessing';

/**
 * Cinematic pass: N8AO for contact shading, subtle bloom for warm lamps and
 * a soft vignette. Medium is the default; low disables postprocessing entirely.
 */
export default function SceneEffects({ quality = 'medium', bloom = true, simple = false }) {
  if (quality === 'low' || simple) return null;

  const high = quality === 'high';

  return (
    <EffectComposer multisampling={high ? 4 : 2} enableNormalPass={false}>
      <N8AO
        halfRes
        quality={high ? 'high' : 'medium'}
        aoSamples={high ? 16 : 8}
        denoiseSamples={high ? 6 : 4}
        denoiseRadius={6}
        aoRadius={1.15}
        distanceFalloff={0.85}
        intensity={high ? 2.6 : 2.2}
        color="#111111"
      />
      {bloom && (
        <Bloom
          mipmapBlur
          luminanceThreshold={1.05}
          luminanceSmoothing={0.4}
          intensity={high ? 0.18 : 0.14}
          levels={high ? 6 : 4}
        />
      )}
      <Vignette
        eskil={false}
        offset={0.26}
        darkness={0.4}
        blendFunction={BlendFunction.NORMAL}
      />
    </EffectComposer>
  );
}
