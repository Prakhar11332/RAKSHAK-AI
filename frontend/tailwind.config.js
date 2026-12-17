/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        asphalt: {
          DEFAULT: '#1A1C1E',
          card: '#25282B',
          border: '#34383C',
        },
        lane: '#F1EEE3',
        nhgreen: '#00633C',
        centreyellow: '#F5B800',
        kerbred: '#C4161C',
        hazardorange: '#E8650A',
      },
      fontFamily: {
        heading: ['Overpass', 'Noto Sans Devanagari', 'Noto Sans Oriya', 'sans-serif'],
        gauge: ['Barlow Condensed', 'Overpass', 'sans-serif'],
        mono: ['Overpass Mono', 'monospace'],
        devanagari: ['Noto Sans Devanagari', 'Overpass', 'sans-serif'],
        oriya: ['Noto Sans Oriya', 'Overpass', 'sans-serif'],
      },
      borderRadius: {
        sign: '5px',
      },
    },
  },
  plugins: [],
}
