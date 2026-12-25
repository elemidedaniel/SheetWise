/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Inter Variable"', 'Inter', 'ui-sans-serif', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
        mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      colors: {
        ink: { DEFAULT: '#18181B', soft: '#3F3F46', muted: '#71717A', faint: '#A1A1AA' },
        line: { DEFAULT: '#E4E4E7', soft: '#F0F0F2' },
        canvas: '#FAFAFA',
        brand: {
          50: '#EEF2FF', 100: '#E0E7FF', 200: '#C7D2FE', 300: '#A5B4FC', 400: '#818CF8',
          500: '#6366F1', 600: '#4F46E5', 700: '#4338CA', 800: '#3730A3', 900: '#312E81',
        },
      },
      fontSize: { '2xs': ['0.6875rem', { lineHeight: '1rem' }] },
      boxShadow: {
        card: '0 1px 2px 0 rgb(24 24 27 / 0.04)',
        pop: '0 4px 16px -4px rgb(24 24 27 / 0.12), 0 2px 4px -2px rgb(24 24 27 / 0.06)',
      },
      borderRadius: { md: '0.5rem', lg: '0.625rem', xl: '0.875rem' },
    },
  },
  plugins: [],
}
