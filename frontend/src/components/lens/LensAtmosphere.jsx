import React, { useEffect, useRef, useState } from 'react';

/**
 * Lens-inspired liquid light stage.
 *
 * A lightweight WebGL backdrop (moving pastel glass blobs + flowing caustic
 * lines) sits behind the app. The pointer acts as a refracting lens with a
 * spring-followed lag; clicks emit a dispersive ripple; glass cards follow the
 * pointer through CSS variables and spring transitions. Falls back to CSS blobs
 * when WebGL is unavailable and respects prefers-reduced-motion.
 */

const VERTEX = `
attribute vec2 a_pos;
void main() {
  gl_Position = vec4(a_pos, 0.0, 1.0);
}
`;

const FRAGMENT = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif

uniform vec2 u_res;
uniform float u_time;
uniform vec2 u_ptr;
uniform vec4 u_ripple;

float hash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float softBlob(vec2 p, vec2 c, float r) {
  vec2 d = p - c;
  return exp(-dot(d, d) / (r * r));
}

vec3 liquid(vec2 p, float t) {
  float w1 = sin((p.x + p.y) * 4.2 + t * 1.6) * 0.045;
  float w2 = sin((p.x - p.y) * 5.1 - t * 1.2) * 0.035;
  vec2 q = p + vec2(w1 + w2, w1 - w2);

  vec2 c1 = vec2(-0.58 + 0.24 * sin(t * 0.72), -0.36 + 0.20 * cos(t * 0.58));
  vec2 c2 = vec2( 0.52 + 0.22 * cos(t * 0.66 + 1.4), -0.20 + 0.24 * sin(t * 0.5));
  vec2 c3 = vec2(-0.10 + 0.30 * sin(t * 0.42 + 2.1), 0.46 + 0.16 * cos(t * 0.61));
  vec2 c4 = vec2( 0.18 + 0.32 * cos(t * 0.37), -0.48 + 0.18 * sin(t * 0.54));

  float b1 = softBlob(q, c1, 0.62);
  float b2 = softBlob(q, c2, 0.52);
  float b3 = softBlob(q, c3, 0.64);
  float b4 = softBlob(q, c4, 0.54);

  // Lens base palette from the design-system preview: misty blue ground,
  // white glass clouds and mint/seafoam light, with a hint of pale periwinkle.
  vec3 base  = vec3(0.812, 0.871, 0.929);
  vec3 white = vec3(0.985, 0.995, 1.0);
  vec3 mist  = vec3(0.663, 0.784, 0.894);
  vec3 peri  = vec3(0.616, 0.718, 0.863);
  vec3 mint  = vec3(0.525, 0.851, 0.718);
  vec3 leaf  = vec3(0.322, 0.733, 0.514);

  vec3 col = base;
  col = mix(col, white, b1 * 0.52);
  col = mix(col, mist, b2 * 0.42);
  col = mix(col, peri, b3 * 0.36);
  col = mix(col, mint, b4 * 0.36);
  col = mix(col, leaf, b2 * b1 * 0.14);

  float c = sin(q.x * 14.0 + sin(q.y * 7.0 + t * 2.2) * 1.5 + t * 1.8)
          * sin(q.y * 12.0 + cos(q.x * 6.0 - t * 1.7) * 1.4);
  float caustic = smoothstep(0.62, 0.98, c * 0.5 + 0.5);
  col = mix(col, vec3(1.0), caustic * 0.22);

  // Soft bright core keeps the stage airy while edges stay pastel.
  col += vec3(0.02) * (1.0 - smoothstep(0.0, 0.9, length(p)));
  return col;
}

void main() {
  vec2 res = u_res;
  float unit = min(res.x, res.y);
  vec2 p = (gl_FragCoord.xy - 0.5 * res) / unit;
  float t = u_time;
  vec3 col = liquid(p, t);

  // Pointer lens: magnified, slightly dispersed refraction + specular rim.
  vec2 ptr = (u_ptr - 0.5 * res) / unit;
  vec2 delta = p - ptr;
  float d = length(delta);
  float lens = smoothstep(0.20, 0.0, d);
  if (lens > 0.002) {
    vec2 dir = delta / max(d, 0.0001);
    vec2 refr = ptr + delta / 1.28;
    vec3 warm = liquid(refr + dir * 0.012, t);
    vec3 cool = liquid(refr - dir * 0.012, t);
    vec3 refracted = vec3(warm.r, mix(warm.g, cool.g, 0.5), cool.b);
    col = mix(col, refracted, lens * 0.62);
    col += vec3(0.02, 0.045, 0.04) * lens * 0.5;

    float ang = atan(delta.y, delta.x);
    float rim = smoothstep(0.007, 0.0, abs(d - 0.165)) * 0.17;
    col += vec3(0.62, 0.95, 0.82) * rim * (0.55 + 0.45 * sin(ang + t * 1.4));
    col += vec3(0.55, 0.72, 0.92)
      * smoothstep(0.006, 0.0, abs(d - 0.178)) * 0.11
      * (0.55 + 0.45 * cos(ang - 1.1));
    col += vec3(1.0) * smoothstep(0.022, 0.0, d) * 0.045;
  }

  // Dispersive click ripple.
  float age = t - u_ripple.z;
  if (age > 0.0 && age < 1.3 && u_ripple.w > 0.0) {
    vec2 rc = (u_ripple.xy - 0.5 * res) / unit;
    float rd = length(p - rc);
    float radius = 0.03 + age * 0.42;
    float fade = 1.0 - age / 1.3;
    float ring = smoothstep(0.018, 0.0, abs(rd - radius)) * fade;
    col = mix(col, vec3(1.0), ring * 0.25);
    col += vec3(0.45, 0.85, 0.68)
      * smoothstep(0.011, 0.0, abs(rd - radius - 0.02)) * fade * 0.26;
    col += vec3(0.52, 0.68, 0.9)
      * smoothstep(0.010, 0.0, abs(rd - radius + 0.017)) * fade * 0.16;
  }

  float grain = (hash(gl_FragCoord.xy + floor(t * 18.0)) - 0.5) * 0.018;
  col += grain;
  gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
}
`;

const PRESS_SELECTOR =
  'button, a.app-nav-link, a.nav-more-item, a.entity-chip, .linkage-tab, .command-item, .bottom-btn';
const TILT_SELECTOR =
  '.stat-card, .view3d-widget, .entity-card, .device-card, .ha-area-card, .scene-card';
const SKIP_SELECTOR = '.canvas-container, input, textarea, select, [data-no-lens-press]';

function isReducedMotion() {
  return typeof window !== 'undefined' &&
    window.matchMedia &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

export default function LensAtmosphere() {
  const canvasRef = useRef(null);
  const [fallback, setFallback] = useState(false);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return undefined;

    const gl = canvas.getContext('webgl', {
      alpha: false,
      antialias: false,
      depth: false,
      stencil: false,
      powerPreference: 'high-performance',
    });
    if (!gl) {
      setFallback(true);
      return undefined;
    }

    const compile = (type, source) => {
      const shader = gl.createShader(type);
      if (!shader) return null;
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
        gl.deleteShader(shader);
        return null;
      }
      return shader;
    };

    const vs = compile(gl.VERTEX_SHADER, VERTEX);
    const fs = compile(gl.FRAGMENT_SHADER, FRAGMENT);
    if (!vs || !fs) {
      if (vs) gl.deleteShader(vs);
      if (fs) gl.deleteShader(fs);
      setFallback(true);
      return undefined;
    }

    const program = gl.createProgram();
    gl.attachShader(program, vs);
    gl.attachShader(program, fs);
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
      gl.deleteProgram(program);
      gl.deleteShader(vs);
      gl.deleteShader(fs);
      setFallback(true);
      return undefined;
    }
    gl.useProgram(program);

    const buffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(
      gl.ARRAY_BUFFER,
      new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]),
      gl.STATIC_DRAW,
    );
    const aPos = gl.getAttribLocation(program, 'a_pos');
    gl.enableVertexAttribArray(aPos);
    gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);

    const uRes = gl.getUniformLocation(program, 'u_res');
    const uTime = gl.getUniformLocation(program, 'u_time');
    const uPtr = gl.getUniformLocation(program, 'u_ptr');
    const uRipple = gl.getUniformLocation(program, 'u_ripple');

    const root = document.documentElement;
    const reduced = isReducedMotion();
    const pointer = {
      x: window.innerWidth * 0.5,
      y: window.innerHeight * 0.32,
      tx: window.innerWidth * 0.5,
      ty: window.innerHeight * 0.32,
    };
    const click = { x: 0, y: 0, time: -10, active: 0 };

    let raf = 0;
    let start = performance.now();
    let lastFrame = start;
    let elapsed = 0;
    let hidden = document.hidden;
    let destroyed = false;
    let hoverCard = null;
    let pressedEl = null;

    const resize = () => {
      const w = window.innerWidth;
      const h = window.innerHeight;
      const scale = w < 760 ? 0.58 : 0.62;
      const cw = Math.max(2, Math.floor(w * scale));
      const ch = Math.max(2, Math.floor(h * scale));
      if (canvas.width !== cw || canvas.height !== ch) {
        canvas.width = cw;
        canvas.height = ch;
      }
      gl.viewport(0, 0, cw, ch);
      if (reduced) draw();
    };

    const toCanvas = (x, y) => [
      (x / Math.max(1, window.innerWidth)) * canvas.width,
      (1 - y / Math.max(1, window.innerHeight)) * canvas.height,
    ];

    const draw = () => {
      const [px, py] = toCanvas(pointer.x, pointer.y);
      const [rx, ry] = toCanvas(click.x, click.y);
      gl.uniform2f(uRes, canvas.width, canvas.height);
      gl.uniform1f(uTime, elapsed);
      gl.uniform2f(uPtr, px, py);
      gl.uniform4f(
        uRipple,
        rx,
        ry,
        reduced ? -10 : click.time,
        reduced ? 0 : click.active,
      );
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    };

    const updateCssLight = () => {
      root.style.setProperty('--lens-x', `${pointer.x.toFixed(1)}px`);
      root.style.setProperty('--lens-y', `${pointer.y.toFixed(1)}px`);
    };

    const tick = (now) => {
      if (destroyed) return;
      if (hidden) {
        raf = 0;
        return;
      }
      const dt = Math.min(0.05, Math.max(0.001, (now - lastFrame) / 1000));
      lastFrame = now;
      elapsed = (now - start) / 1000;
      const follow = 1 - Math.exp(-7.5 * dt);
      pointer.x += (pointer.tx - pointer.x) * follow;
      pointer.y += (pointer.ty - pointer.y) * follow;
      updateCssLight();
      draw();
      raf = window.requestAnimationFrame(tick);
    };

    const wake = () => {
      if (destroyed || reduced || hidden || raf) return;
      lastFrame = performance.now();
      raf = window.requestAnimationFrame(tick);
    };

    const onVisibility = () => {
      hidden = document.hidden;
      if (hidden) {
        if (raf) window.cancelAnimationFrame(raf);
        raf = 0;
      } else {
        wake();
      }
    };

    const spawnRipple = (x, y) => {
      if (reduced) return;
      const ripple = document.createElement('span');
      ripple.className = 'lens-ripple';
      ripple.style.left = `${x}px`;
      ripple.style.top = `${y}px`;
      document.body.appendChild(ripple);
      const remove = () => ripple.remove();
      ripple.addEventListener('animationend', remove, { once: true });
      window.setTimeout(remove, 1300);
    };

    const clearPressed = () => {
      if (!pressedEl) return;
      pressedEl.classList.remove('lens-pressing');
      pressedEl.style.removeProperty('--press-x');
      pressedEl.style.removeProperty('--press-y');
      pressedEl = null;
    };

    const onPointerMove = (event) => {
      if (event.pointerType === 'touch') return;
      pointer.tx = event.clientX;
      pointer.ty = event.clientY;
      if (reduced) {
        pointer.x = pointer.tx;
        pointer.y = pointer.ty;
        updateCssLight();
      }

      if (reduced) return;
      const target = event.target instanceof Element ? event.target : null;
      const card = target ? target.closest(TILT_SELECTOR) : null;
      if (card !== hoverCard) {
        if (hoverCard) {
          hoverCard.style.removeProperty('--tilt-x');
          hoverCard.style.removeProperty('--tilt-y');
        }
        hoverCard = card;
      }
      if (hoverCard) {
        const rect = hoverCard.getBoundingClientRect();
        if (rect.width > 0 && rect.height > 0) {
          const rx = ((event.clientX - (rect.left + rect.width / 2)) / (rect.width / 2)) * 2.4;
          const ry = ((event.clientY - (rect.top + rect.height / 2)) / (rect.height / 2)) * -2.2;
          hoverCard.style.setProperty('--tilt-x', `${rx.toFixed(2)}deg`);
          hoverCard.style.setProperty('--tilt-y', `${ry.toFixed(2)}deg`);
        }
      }
    };

    const onPointerDown = (event) => {
      if (event.button !== 0) return;
      const target = event.target instanceof Element ? event.target : null;
      if (target && target.closest(SKIP_SELECTOR)) return;
      spawnRipple(event.clientX, event.clientY);

      if (!reduced) {
        click.x = event.clientX;
        click.y = event.clientY;
        click.time = elapsed;
        click.active = 1;
      }

      if (!reduced && target) {
        const pressTarget = target.closest(PRESS_SELECTOR);
        if (pressTarget) {
          clearPressed();
          const rect = pressTarget.getBoundingClientRect();
          const dx = Math.max(-2.5, Math.min(2.5, (event.clientX - (rect.left + rect.width / 2)) * 0.07));
          const dy = Math.max(-2.5, Math.min(2.5, (event.clientY - (rect.top + rect.height / 2)) * 0.07));
          pressTarget.style.setProperty('--press-x', `${dx.toFixed(2)}px`);
          pressTarget.style.setProperty('--press-y', `${dy.toFixed(2)}px`);
          pressTarget.classList.add('lens-pressing');
          pressedEl = pressTarget;
        }
      }
    };

    const onPointerUp = () => {
      clearPressed();
    };

    const onWindowBlur = () => {
      clearPressed();
    };

    const onPointerLeave = () => {
      if (!hoverCard) return;
      hoverCard.style.removeProperty('--tilt-x');
      hoverCard.style.removeProperty('--tilt-y');
      hoverCard = null;
    };

    window.addEventListener('resize', resize);
    window.addEventListener('pointermove', onPointerMove, { passive: true });
    window.addEventListener('pointerdown', onPointerDown, { passive: true });
    window.addEventListener('pointerup', onPointerUp, { passive: true });
    window.addEventListener('pointercancel', onPointerUp, { passive: true });
    window.addEventListener('blur', onWindowBlur);
    document.addEventListener('visibilitychange', onVisibility);
    document.addEventListener('pointerleave', onPointerLeave);

    resize();
    updateCssLight();
    if (reduced) {
      elapsed = 0;
      draw();
    } else {
      wake();
    }

    return () => {
      destroyed = true;
      if (raf) window.cancelAnimationFrame(raf);
      clearPressed();
      if (hoverCard) {
        hoverCard.style.removeProperty('--tilt-x');
        hoverCard.style.removeProperty('--tilt-y');
      }
      window.removeEventListener('resize', resize);
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerdown', onPointerDown);
      window.removeEventListener('pointerup', onPointerUp);
      window.removeEventListener('pointercancel', onPointerUp);
      window.removeEventListener('blur', onWindowBlur);
      document.removeEventListener('visibilitychange', onVisibility);
      document.removeEventListener('pointerleave', onPointerLeave);
      root.style.removeProperty('--lens-x');
      root.style.removeProperty('--lens-y');
      gl.deleteBuffer(buffer);
      gl.deleteProgram(program);
      gl.deleteShader(vs);
      gl.deleteShader(fs);
    };
  }, []);

  return (
    <div
      className={`lens-atmosphere ${fallback ? 'is-fallback' : ''}`}
      aria-hidden="true"
      data-testid="lens-atmosphere"
    >
      {!fallback && <canvas ref={canvasRef} />}
      {fallback && (
        <div className="lens-fallback-blobs">
          <span />
          <span />
          <span />
          <span />
        </div>
      )}
    </div>
  );
}
