import * as THREE from 'three';

/**
 * Runtime generated PBR textures.
 *
 * Everything is generated with the 2D canvas API so the project stays
 * self-contained: no binary texture assets, no network requests, and the
 * grayscale maps can be tinted by the per-object color.
 */

const cache = new Map();

function canUseCanvas() {
  return typeof document !== 'undefined' && typeof document.createElement === 'function';
}

function rng(seed) {
  let t = seed >>> 0;
  return () => {
    t += 0x6d2b79f5;
    let r = Math.imul(t ^ (t >>> 15), 1 | t);
    r ^= r + Math.imul(r ^ (r >>> 7), 61 | r);
    return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
  };
}

function makeCanvas(size) {
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  return canvas;
}

function toTexture(canvas, { srgb = false } = {}) {
  const texture = new THREE.CanvasTexture(canvas);
  texture.wrapS = THREE.RepeatWrapping;
  texture.wrapT = THREE.RepeatWrapping;
  texture.anisotropy = 8;
  if (srgb) texture.colorSpace = THREE.SRGBColorSpace;
  texture.needsUpdate = true;
  return texture;
}

function cloneRepeat(texture, rx, ry) {
  const clone = texture.clone();
  clone.repeat.set(rx, ry);
  clone.needsUpdate = true;
  return clone;
}

function getCached(key, factory) {
  if (!cache.has(key)) cache.set(key, factory());
  return cache.get(key);
}

function paintWoodFloor({
  hue = 30,
  hueRange = 4,
  saturation = 5,
  light = 30,
  lightRange = 9,
  seed = 20261207,
} = {}) {
  const size = 1024;
  const planks = 8;
  const plankHeight = size / planks;
  const rand = rng(seed);

  const color = makeCanvas(size);
  const rough = makeCanvas(size);
  const bump = makeCanvas(size);
  const cc = color.getContext('2d');
  const rc = rough.getContext('2d');
  const bc = bump.getContext('2d');

  for (let i = 0; i < planks; i += 1) {
    const plankHue = hue + rand() * hueRange;
    const plankLight = light + rand() * lightRange;
    cc.fillStyle = `hsl(${plankHue}, ${saturation}%, ${plankLight}%)`;
    cc.fillRect(0, i * plankHeight, size, plankHeight);

    rc.fillStyle = `hsl(0, 0%, ${58 + rand() * 10}%)`;
    rc.fillRect(0, i * plankHeight, size, plankHeight);

    bc.fillStyle = `hsl(0, 0%, ${48 + rand() * 8}%)`;
    bc.fillRect(0, i * plankHeight, size, plankHeight);

    // Long planks keep the floor from reading as square tiles when the
    // texture repeats across the large ground plane.

    for (let g = 0; g < 90; g += 1) {
      const y = i * plankHeight + 4 + rand() * (plankHeight - 8);
      const x = rand() * size;
      const len = 30 + rand() * 220;
      const alpha = 0.03 + rand() * 0.09;
      const wobble = 0.6 + rand() * 2.2;

      cc.strokeStyle = `rgba(52, 30, 15, ${alpha})`;
      cc.lineWidth = 0.5 + rand() * 1.1;
      cc.beginPath();
      cc.moveTo(x, y);
      for (let s = 1; s <= 4; s += 1) {
        cc.lineTo(x + (len * s) / 4, y + Math.sin(s * 1.7 + g) * wobble);
      }
      cc.stroke();

      bc.strokeStyle = `rgba(24, 24, 24, ${0.08 + alpha})`;
      bc.lineWidth = 1;
      bc.beginPath();
      bc.moveTo(x, y);
      bc.lineTo(x + len, y);
      bc.stroke();

      rc.strokeStyle = `rgba(28, 28, 28, ${alpha * 0.8})`;
      rc.lineWidth = 0.8;
      rc.beginPath();
      rc.moveTo(x, y);
      rc.lineTo(x + len, y);
      rc.stroke();
    }

    if (rand() > 0.55) {
      const kx = 60 + rand() * (size - 120);
      const ky = i * plankHeight + plankHeight * 0.35 + rand() * plankHeight * 0.3;
      cc.fillStyle = 'rgba(48, 28, 14, 0.22)';
      cc.beginPath();
      cc.ellipse(kx, ky, 5 + rand() * 6, 2 + rand() * 3, rand() * 0.8, 0, Math.PI * 2);
      cc.fill();
      bc.fillStyle = 'rgba(20, 20, 20, 0.35)';
      bc.beginPath();
      bc.ellipse(kx, ky, 5, 2.5, 0, 0, Math.PI * 2);
      bc.fill();
    }
  }

  for (let i = 1; i < planks; i += 1) {
    const y = i * plankHeight;
    cc.fillStyle = 'rgba(34, 21, 12, 0.62)';
    cc.fillRect(0, y - 1.5, size, 3);
    rc.fillStyle = 'rgba(238, 238, 238, 0.85)';
    rc.fillRect(0, y - 1.5, size, 3);
    bc.fillStyle = 'rgba(18, 18, 18, 0.85)';
    bc.fillRect(0, y - 1.5, size, 3);
  }

  return { color, rough, bump };
}

function paintBedroomWoodFloor() {
  return paintWoodFloor({
    hue: 27,
    hueRange: 4,
    saturation: 18,
    light: 36,
    lightRange: 8,
    seed: 20261209,
  });
}

/**
 * Warm stone with a subtle horizontal grain: used for the living/dining
 * floor so it reads as stone-wood rather than plain timber.
 */
function paintStoneWoodFloor() {
  const size = 1024;
  const rand = rng(20261210);
  const color = makeCanvas(size);
  const rough = makeCanvas(size);
  const bump = makeCanvas(size);
  const cc = color.getContext('2d');
  const rc = rough.getContext('2d');
  const bc = bump.getContext('2d');

  cc.fillStyle = '#cbc7bf';
  cc.fillRect(0, 0, size, size);
  rc.fillStyle = 'hsl(0, 0%, 52%)';
  rc.fillRect(0, 0, size, size);
  bc.fillStyle = 'hsl(0, 0%, 50%)';
  bc.fillRect(0, 0, size, size);

  for (let i = 0; i < 14000; i += 1) {
    const x = rand() * size;
    const y = rand() * size;
    const shade = 150 + rand() * 80;
    cc.fillStyle = `rgba(${shade}, ${shade - 4}, ${shade - 10}, ${0.02 + rand() * 0.035})`;
    cc.fillRect(x, y, 1 + rand() * 2, 1 + rand() * 2);
    bc.fillStyle = `rgba(80, 80, 80, ${0.01 + rand() * 0.02})`;
    bc.fillRect(x, y, 1, 1);
  }

  for (let i = 0; i < 36; i += 1) {
    const startX = rand() * size;
    const startY = rand() * size;
    cc.strokeStyle = `rgba(112, 108, 100, ${0.05 + rand() * 0.08})`;
    cc.lineWidth = 0.6 + rand() * 1.6;
    cc.beginPath();
    cc.moveTo(startX, startY);
    cc.bezierCurveTo(
      startX + (rand() - 0.5) * 220,
      startY + (rand() - 0.5) * 90,
      startX + (rand() - 0.5) * 340,
      startY + (rand() - 0.5) * 140,
      startX + (rand() - 0.5) * 460,
      startY + (rand() - 0.5) * 180,
    );
    cc.stroke();
  }

  // Soft horizontal grain lines, like brushed travertine.
  for (let i = 0; i < 260; i += 1) {
    const y = rand() * size;
    const x = rand() * size;
    const len = 40 + rand() * 260;
    cc.strokeStyle = `rgba(96, 90, 80, ${0.02 + rand() * 0.05})`;
    cc.lineWidth = 0.4 + rand() * 1.1;
    cc.beginPath();
    cc.moveTo(x, y);
    cc.lineTo(x + len, y + (rand() - 0.5) * 1.5);
    cc.stroke();
    bc.strokeStyle = `rgba(70, 70, 70, ${0.02 + rand() * 0.03})`;
    bc.lineWidth = 0.8;
    bc.beginPath();
    bc.moveTo(x, y);
    bc.lineTo(x + len, y);
    bc.stroke();
  }

  // Large slab joints.
  for (let i = 1; i < 4; i += 1) {
    const y = (i * size) / 4;
    cc.fillStyle = 'rgba(92, 88, 82, 0.14)';
    cc.fillRect(0, y - 1, size, 2);
    rc.fillStyle = 'rgba(236, 236, 236, 0.5)';
    rc.fillRect(0, y - 1, size, 2);
    bc.fillStyle = 'rgba(40, 40, 40, 0.45)';
    bc.fillRect(0, y - 1, size, 2);
  }

  return { color, rough, bump };
}

function paintWoodPanel() {
  const size = 512;
  const rand = rng(74121);
  const color = makeCanvas(size);
  const rough = makeCanvas(size);
  const bump = makeCanvas(size);
  const cc = color.getContext('2d');
  const rc = rough.getContext('2d');
  const bc = bump.getContext('2d');

  cc.fillStyle = '#e2e2e2';
  cc.fillRect(0, 0, size, size);
  rc.fillStyle = 'hsl(0, 0%, 62%)';
  rc.fillRect(0, 0, size, size);
  bc.fillStyle = 'hsl(0, 0%, 50%)';
  bc.fillRect(0, 0, size, size);

  for (let i = 0; i < 220; i += 1) {
    const x = rand() * size;
    const alpha = 0.02 + rand() * 0.07;
    cc.strokeStyle = `rgba(42, 42, 42, ${alpha})`;
    cc.lineWidth = 0.5 + rand() * 1.6;
    cc.beginPath();
    cc.moveTo(x, 0);
    for (let y = 0; y <= size; y += 16) {
      cc.lineTo(x + Math.sin(y * 0.016 + i) * (2 + rand() * 5), y);
    }
    cc.stroke();

    bc.strokeStyle = `rgba(30, 30, 30, ${alpha * 0.9})`;
    bc.lineWidth = 1;
    bc.beginPath();
    bc.moveTo(x, 0);
    bc.lineTo(x, size);
    bc.stroke();
  }

  return { color, rough, bump };
}

function paintFabric() {
  const size = 512;
  const rand = rng(99173);
  const color = makeCanvas(size);
  const rough = makeCanvas(size);
  const bump = makeCanvas(size);
  const cc = color.getContext('2d');
  const rc = rough.getContext('2d');
  const bc = bump.getContext('2d');

  cc.fillStyle = '#ececec';
  cc.fillRect(0, 0, size, size);
  rc.fillStyle = 'hsl(0, 0%, 76%)';
  rc.fillRect(0, 0, size, size);
  bc.fillStyle = 'hsl(0, 0%, 50%)';
  bc.fillRect(0, 0, size, size);

  for (let x = 0; x < size; x += 3) {
    cc.fillStyle = `rgba(42, 42, 42, ${0.015 + rand() * 0.02})`;
    cc.fillRect(x, 0, 1, size);
    bc.fillStyle = 'rgba(70, 70, 70, 0.08)';
    bc.fillRect(x, 0, 1, size);
  }
  for (let y = 0; y < size; y += 3) {
    cc.fillStyle = `rgba(42, 42, 42, ${0.015 + rand() * 0.02})`;
    cc.fillRect(0, y, size, 1);
    bc.fillStyle = 'rgba(180, 180, 180, 0.08)';
    bc.fillRect(0, y, size, 1);
  }
  for (let i = 0; i < 2400; i += 1) {
    const x = rand() * size;
    const y = rand() * size;
    cc.fillStyle = `rgba(40, 40, 40, ${0.01 + rand() * 0.025})`;
    cc.fillRect(x, y, 1, 1 + rand() * 2);
    rc.fillStyle = `rgba(255, 255, 255, ${0.02 + rand() * 0.03})`;
    rc.fillRect(x, y, 1, 1);
  }

  return { color, rough, bump };
}

function paintPlaster() {
  const size = 512;
  const rand = rng(55219);
  const color = makeCanvas(size);
  const rough = makeCanvas(size);
  const bump = makeCanvas(size);
  const cc = color.getContext('2d');
  const rc = rough.getContext('2d');
  const bc = bump.getContext('2d');

  cc.fillStyle = '#f2f2f2';
  cc.fillRect(0, 0, size, size);
  rc.fillStyle = 'hsl(0, 0%, 84%)';
  rc.fillRect(0, 0, size, size);
  bc.fillStyle = 'hsl(0, 0%, 50%)';
  bc.fillRect(0, 0, size, size);

  for (let i = 0; i < 6000; i += 1) {
    const x = rand() * size;
    const y = rand() * size;
    const alpha = 0.01 + rand() * 0.02;
    cc.fillStyle = `rgba(80, 80, 80, ${alpha})`;
    cc.fillRect(x, y, 1, 1);
    bc.fillStyle = `rgba(100, 100, 100, ${alpha})`;
    bc.fillRect(x, y, 1, 1);
  }
  for (let i = 0; i < 26; i += 1) {
    const x = rand() * size;
    const y = rand() * size;
    cc.strokeStyle = `rgba(90, 90, 90, ${0.015 + rand() * 0.02})`;
    cc.lineWidth = 1 + rand() * 2;
    cc.beginPath();
    cc.arc(x, y, 20 + rand() * 50, rand() * Math.PI, rand() * Math.PI + 1.2);
    cc.stroke();
  }

  return { color, rough, bump };
}

function paintStone() {
  const size = 512;
  const rand = rng(13871);
  const color = makeCanvas(size);
  const rough = makeCanvas(size);
  const bump = makeCanvas(size);
  const cc = color.getContext('2d');
  const rc = rough.getContext('2d');
  const bc = bump.getContext('2d');

  cc.fillStyle = '#e6e6e6';
  cc.fillRect(0, 0, size, size);
  rc.fillStyle = 'hsl(0, 0%, 34%)';
  rc.fillRect(0, 0, size, size);
  bc.fillStyle = 'hsl(0, 0%, 50%)';
  bc.fillRect(0, 0, size, size);

  for (let i = 0; i < 9000; i += 1) {
    const x = rand() * size;
    const y = rand() * size;
    const shade = 80 + rand() * 120;
    cc.fillStyle = `rgba(${shade}, ${shade}, ${shade}, ${0.02 + rand() * 0.03})`;
    cc.fillRect(x, y, 1, 1);
  }
  for (let i = 0; i < 14; i += 1) {
    const startX = rand() * size;
    const startY = rand() * size;
    cc.strokeStyle = `rgba(70, 70, 70, ${0.06 + rand() * 0.08})`;
    cc.lineWidth = 0.6 + rand() * 2;
    cc.beginPath();
    cc.moveTo(startX, startY);
    cc.bezierCurveTo(
      startX + (rand() - 0.5) * 180,
      startY + (rand() - 0.5) * 180,
      startX + (rand() - 0.5) * 260,
      startY + (rand() - 0.5) * 260,
      startX + (rand() - 0.5) * 320,
      startY + (rand() - 0.5) * 320,
    );
    cc.stroke();
  }

  return { color, rough, bump };
}

function paintRug() {
  const size = 512;
  const rand = rng(77123);
  const color = makeCanvas(size);
  const rough = makeCanvas(size);
  const bump = makeCanvas(size);
  const cc = color.getContext('2d');
  const rc = rough.getContext('2d');
  const bc = bump.getContext('2d');

  cc.fillStyle = '#e8e8e8';
  cc.fillRect(0, 0, size, size);
  rc.fillStyle = 'hsl(0, 0%, 82%)';
  rc.fillRect(0, 0, size, size);
  bc.fillStyle = 'hsl(0, 0%, 50%)';
  bc.fillRect(0, 0, size, size);

  for (let y = 0; y < size; y += 6) {
    for (let x = 0; x < size; x += 6) {
      const shade = 180 + rand() * 50;
      cc.fillStyle = `rgba(${shade}, ${shade}, ${shade}, 0.35)`;
      cc.fillRect(x, y, 5, 5);
      bc.fillStyle = `rgba(${shade}, ${shade}, ${shade}, 0.3)`;
      bc.fillRect(x, y, 5, 5);
    }
  }
  for (let i = 0; i < 3000; i += 1) {
    const x = rand() * size;
    const y = rand() * size;
    cc.fillStyle = `rgba(60, 60, 60, ${0.02 + rand() * 0.04})`;
    cc.fillRect(x, y, 1, 2);
  }

  return { color, rough, bump };
}

function buildMaps(painter, { srgb = true } = {}) {
  if (!canUseCanvas()) return null;
  const painted = painter();
  return {
    map: toTexture(painted.color, { srgb }),
    roughnessMap: toTexture(painted.rough),
    bumpMap: toTexture(painted.bump),
  };
}

function cloneMaps(base, repeatX, repeatY) {
  if (!base) return null;
  return {
    map: cloneRepeat(base.map, repeatX, repeatY),
    roughnessMap: cloneRepeat(base.roughnessMap, repeatX, repeatY),
    bumpMap: cloneRepeat(base.bumpMap, repeatX, repeatY),
  };
}

export function woodFloorMaps(repeatX = 40, repeatY = 40) {
  return cloneMaps(
    getCached('woodFloor', () => buildMaps(() => paintWoodFloor())),
    repeatX,
    repeatY,
  );
}

export function bedroomWoodFloorMaps(repeatX = 1, repeatY = 1) {
  return cloneMaps(
    getCached('bedroomWoodFloor', () => buildMaps(paintBedroomWoodFloor)),
    repeatX,
    repeatY,
  );
}

export function stoneWoodFloorMaps(repeatX = 1, repeatY = 1) {
  return cloneMaps(
    getCached('stoneWoodFloor', () => buildMaps(paintStoneWoodFloor)),
    repeatX,
    repeatY,
  );
}

export function stoneFloorMaps(repeatX = 1, repeatY = 1) {
  return cloneMaps(
    getCached('stoneFloor', () => buildMaps(paintStone)),
    repeatX,
    repeatY,
  );
}

export function woodFurnitureMaps() {
  return getCached('woodFurniture', () => buildMaps(paintWoodPanel));
}

export function fabricMaps() {
  return getCached('fabric', () => buildMaps(paintFabric));
}

export function plasterMaps(repeat = 2) {
  const base = getCached('plaster', () => buildMaps(paintPlaster));
  if (!base) return null;
  return {
    map: cloneRepeat(base.map, repeat, repeat),
    roughnessMap: cloneRepeat(base.roughnessMap, repeat, repeat),
    bumpMap: cloneRepeat(base.bumpMap, repeat, repeat),
  };
}

export function stoneMaps() {
  return getCached('stone', () => buildMaps(paintStone));
}

export function rugMaps(repeat = 2) {
  const base = getCached('rug', () => buildMaps(paintRug));
  if (!base) return null;
  return {
    map: cloneRepeat(base.map, repeat, repeat),
    roughnessMap: cloneRepeat(base.roughnessMap, repeat, repeat),
    bumpMap: cloneRepeat(base.bumpMap, repeat, repeat),
  };
}


