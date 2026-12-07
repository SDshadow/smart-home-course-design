import { Bloom, EffectComposer, N8AO, Vignette } from '@react-three/postprocessing';
import { BlendFunction } from 'postprocessing';

/**
 * Cinematic pass: N8AO for contact shading, subtle bloom for warm lamps and
 * a soft vignette. Kept in one place so quality can be tuned or disabled.
 */
export default function SceneEffects({ quality = 'high' }) {
  const high = quality === 'high';

  return (
    <EffectComposer multisampling={4} enableNormalPass={false}>
      <N8AO
        halfRes
        quality={high ? 'high' : 'medium'}
        aoSamples={high ? 16 : 8}
        denoiseSamples={high ? 6 : 4}
        denoiseRadius={6}
        aoRadius={1.15}
        distanceFalloff={0.85}
        intensity={2.6}
        color="#1a120c"
      />
      <Bloom
        mipmapBlur
        luminanceThreshold={1.05}
        luminanceSmoothing={0.4}
        intensity={0.18}
        levels={6}
      />
      <Vignette
        eskil={false}
        offset={0.26}
        darkness={0.4}
        blendFunction={BlendFunction.NORMAL}
      />
    </EffectComposer>
  );
}

