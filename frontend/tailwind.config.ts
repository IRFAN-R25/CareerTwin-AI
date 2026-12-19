import type { Config } from 'tailwindcss';

const config: Config = {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          50: '#F0F4FA',
          100: '#DCE5F2',
          200: '#B8CAE6',
          700: '#1B3668',
          800: '#13274D',
          900: '#0B1933',
          950: '#071024',
        },
        royal: {
          50: '#EFF4FF',
          100: '#DBE6FE',
          200: '#BFD3FE',
          500: '#2F62EB',
          600: '#1D4ED8',
          700: '#1E40AF',
        },
        ai: {
          50: '#F6F3FF',
          100: '#EDE8FE',
          200: '#DDD4FE',
          500: '#7C3AED',
          600: '#6D28D9',
          700: '#5B21B6',
        },
      },
      fontFamily: {
        sans: [
          'Inter',
          '-apple-system',
          'BlinkMacSystemFont',
          'Segoe UI',
          'Roboto',
          'sans-serif',
        ],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      boxShadow: {
        card: '0 1px 2px 0 rgba(11, 25, 51, 0.04), 0 1px 3px 0 rgba(11, 25, 51, 0.06)',
        elevated: '0 8px 24px -6px rgba(11, 25, 51, 0.09), 0 2px 6px -1px rgba(11, 25, 51, 0.04)',
        subtle: '0 1px 2px 0 rgba(11, 25, 51, 0.03)',
      },
      keyframes: {
        'fade-up': {
          '0%': { opacity: '0', transform: 'translateY(10px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'fade-in': {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
      },
      animation: {
        'fade-up': 'fade-up 320ms cubic-bezier(0.2, 0.8, 0.2, 1) both',
        'fade-in': 'fade-in 240ms ease-out both',
      },
    },
  },
  plugins: [],
};

export default config;
