/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        '3wm-blue': '#00BFFF',
        '3wm-green': '#00FF9F',
        '3wm-lime': '#7FFF00',
      }
    },
  },
  plugins: [],
}
