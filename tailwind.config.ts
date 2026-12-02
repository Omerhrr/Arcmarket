import type { Config } from 'tailwindcss'

export default <Partial<Config>>{
  theme: {
    extend: {
      colors: {
        ink: {
          950: '#0a0d14',
          900: '#0d1117',
          850: '#11161f',
          800: '#151b26',
          700: '#1c2431',
          600: '#242e3e',
          500: '#2e3a4d',
        },
        mist: {
          DEFAULT: '#8b98a9',
          dim: '#64748b',
          bright: '#c6d0dc',
        },
        paper: {
          DEFAULT: '#e8edf4',
          dim: '#9aa7b8',
        },
        yes: {
          DEFAULT: '#22c55e',
          soft: '#0f2a1c',
          line: '#1d4d33',
        },
        no: {
          DEFAULT: '#ef4444',
          soft: '#2a1215',
          line: '#5c2020',
        },
        arc: {
          DEFAULT: '#14b8a6',
          violet: '#8b5cf6',
        },
        brand: {
          gold: '#f5b544',
        },
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
        mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'Consolas', 'monospace'],
      },
      boxShadow: {
        card: '0 1px 2px rgba(0,0,0,.35), 0 8px 24px -12px rgba(0,0,0,.5)',
        glow: '0 0 24px -6px rgba(20,184,166,.45)',
      },
      animation: {
        'pulse-dot': 'pulseDot 1.6s ease-in-out infinite',
        'fade-up': 'fadeUp .35s ease both',
      },
      keyframes: {
        pulseDot: {
          '0%, 100%': { opacity: '1', transform: 'scale(1)' },
          '50%': { opacity: '.35', transform: 'scale(.82)' },
        },
        fadeUp: {
          '0%': { opacity: '0', transform: 'translateY(6px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
      },
    },
  },
}
