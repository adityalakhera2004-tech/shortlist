/** @type {import('tailwindcss').Config} */
const token = (name) => `rgb(var(--${name}) / <alpha-value>)`

export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        canvas: token('canvas'),
        surface: token('surface'),
        raised: token('raised'),
        border: token('border'),
        ink: { DEFAULT: token('ink'), 2: token('ink-2'), 3: token('ink-3') },
        signal: { DEFAULT: token('signal'), strong: token('signal-strong') },
        steel: token('steel'),
        match: token('match'),
        gap: token('gap'),
        soft: token('soft'),
      },
      fontFamily: {
        sans: ['Geist', 'ui-sans-serif', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
        mono: ['Geist Mono', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      fontSize: {
        '2xs': ['11px', '15px'],
        xs: ['12px', '16px'],
        sm: ['13px', '19px'],
        base: ['14px', '21px'],
        md: ['15px', '22px'],
        lg: ['18px', '24px'],
        xl: ['22px', '28px'],
        '2xl': ['30px', '34px'],
        '3xl': ['44px', '44px'],
      },
      borderRadius: { xs: '3px', sm: '5px', md: '7px', lg: '10px' },
      keyframes: {
        'tag-in': { from: { opacity: 0, transform: 'translateY(3px) scale(0.96)' }, to: { opacity: 1, transform: 'none' } },
        'drawer-in': { from: { transform: 'translateX(24px)', opacity: 0 }, to: { transform: 'none', opacity: 1 } },
        'fade-in': { from: { opacity: 0 }, to: { opacity: 1 } },
        'row-in': { from: { opacity: 0, transform: 'translateY(-4px)' }, to: { opacity: 1, transform: 'none' } },
        scan: { '0%': { transform: 'translateX(-100%)' }, '100%': { transform: 'translateX(250%)' } },
      },
      animation: {
        'tag-in': 'tag-in 220ms cubic-bezier(.2,.8,.2,1) both',
        'drawer-in': 'drawer-in 260ms cubic-bezier(.2,.8,.2,1) both',
        'fade-in': 'fade-in 200ms ease-out both',
        'row-in': 'row-in 260ms cubic-bezier(.2,.8,.2,1) both',
        scan: 'scan 1.1s ease-in-out infinite',
      },
    },
  },
  plugins: [],
}
