export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        // KEF design tokens — neutrals
        bg: 'var(--c-bg)',
        surface: {
          DEFAULT: 'var(--c-surface)',
          2: 'var(--c-surface-2)',
        },
        line: {
          DEFAULT: 'var(--c-line)',
          2: 'var(--c-line-2)',
        },
        mute: 'var(--c-mute)',
        text: {
          DEFAULT: 'var(--c-text)',
          2: 'var(--c-text-2)',
          3: 'var(--c-text-3)',
          4: 'var(--c-text-4)',
        },
        // Accent
        accent: {
          DEFAULT: 'var(--c-accent)',
          2: 'var(--c-accent-2)',
          soft: 'var(--c-accent-soft)',
          line: 'var(--c-accent-line)',
        },
        // Semantic (scoring only)
        good: {
          DEFAULT: 'var(--c-good)',
          bg: 'var(--c-good-bg)',
        },
        warn: {
          DEFAULT: 'var(--c-warn)',
          bg: 'var(--c-warn-bg)',
        },
        bad: {
          DEFAULT: 'var(--c-bad)',
          bg: 'var(--c-bad-bg)',
        },
      },
      borderRadius: {
        sm: 'var(--r-sm)',
        md: 'var(--r-md)',
        lg: 'var(--r-lg)',
      },
      boxShadow: {
        '1': 'var(--shadow-1)',
        '2': 'var(--shadow-2)',
        pop: 'var(--shadow-pop)',
      },
      fontFamily: {
        sans: 'var(--font-sans)',
        mono: 'var(--font-mono)',
      },
    },
  },
};
