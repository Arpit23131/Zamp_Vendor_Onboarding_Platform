/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          50: '#eef3fb',
          100: '#d8e3f5',
          200: '#b3c7e9',
          300: '#84a3d7',
          400: '#547cc0',
          500: '#365da6',
          600: '#274a89',
          700: '#1e3a6e',
          800: '#17305a',
          900: '#0f2b5b',
          950: '#081a38',
        },
      },
      boxShadow: {
        card: '0 1px 2px 0 rgba(15, 43, 91, 0.06), 0 1px 3px 0 rgba(15, 43, 91, 0.08)',
        pop: '0 12px 32px -12px rgba(15, 43, 91, 0.28)',
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
