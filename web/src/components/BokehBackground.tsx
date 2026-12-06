import { Particles, ParticlesProvider } from '@tsparticles/react';
import { loadSlim } from '@tsparticles/slim';
import type { ISourceOptions } from '@tsparticles/engine';

/** White out-of-focus bokeh circles drifting slowly — the
 *  cachemeifyoucan.dev background mood, via the tsparticles slim preset. */
export const bokehOptions: ISourceOptions = {
  background: { color: { value: 'transparent' } },
  fpsLimit: 60,
  detectRetina: true,
  particles: {
    number: { value: 55, density: { enable: true, height: 1000, width: 1000 } },
    color: { value: '#ffffff' },
    opacity: {
      value: { min: 0.05, max: 0.35 },
      animation: { enable: true, speed: 0.25, sync: false },
    },
    size: {
      value: { min: 2, max: 5 },
      animation: { enable: true, speed: 0.3, sync: true },
    },
    move: {
      enable: true,
      speed: 0.3,
      direction: 'none',
      random: true,
      straight: false,
      outModes: { default: 'out' },
    },
    shape: { type: 'circle' },
    blur: { enable: true, value: 3, opacity: 0.5 },
  },
};

export default function BokehBackground() {
  return (
    <div
      aria-hidden
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 0,
        pointerEvents: 'none',
        background: 'var(--color-bg)',
      }}
    >
      <ParticlesProvider init={loadSlim}>
        <Particles
          id="flowroll-bokeh"
          options={bokehOptions}
          style={{ width: '100%', height: '100%' }}
        />
      </ParticlesProvider>
    </div>
  );
}
