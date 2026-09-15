/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
    "./*.{js,ts,jsx,tsx}"
  ],
  theme: {
    extend: {
      colors: {
        ink: "#171717",
        canvas: "#fafafa",
        hairline: "#ebebeb"
      }
    },
  },
  plugins: [],
}
