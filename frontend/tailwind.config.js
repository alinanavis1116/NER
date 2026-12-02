/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        moss: {
          50: '#f1f6ee', 100: '#dfeadb', 200: '#bfd5b7', 300: '#97b98d', 400: '#6f9b64',
          500: '#4f7f47', 600: '#3d6537', 700: '#325130', 800: '#2a412a', 900: '#1f2f20',
        },
        bark: {
          50: '#f7f2ec', 100: '#ebe0d2', 200: '#d6bfa4', 300: '#bb9977', 400: '#a07a55',
          500: '#85613f', 600: '#6b4d33', 700: '#553d2a', 800: '#3f2d20', 900: '#2b1f16',
        },
        sand: { 50: '#fcfaf5', 100: '#f7f2e7', 200: '#efe6d2', 300: '#e3d6b8' },
        clay: { 400: '#cf7a63', 500: '#b5533c', 600: '#98432f', 700: '#7a3626' },
        sun: { 400: '#e6b350', 500: '#d9a441', 600: '#b7862c' },
        river: { 400: '#5f9ba7', 500: '#3f7f8c', 600: '#31656f' },
      },
      fontFamily: {
        display: ['Fraunces', 'Georgia', 'serif'],
        sans: ['"DM Sans"', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
      },
      boxShadow: {
        leaf: '0 1px 2px rgba(42, 65, 42, 0.08), 0 8px 24px -8px rgba(42, 65, 42, 0.18)',
      },
    },
  },
  plugins: [],
};
