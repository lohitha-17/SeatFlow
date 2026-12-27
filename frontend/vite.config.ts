// Enable React support
import react from '@vitejs/plugin-react'

// Import Vite configuration helper
import { defineConfig } from 'vite'

// Enable Tailwind CSS
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  // Enable developer tools during development
  devtools: {
    apply: 'serve',
  },

  // Register frontend plugins
  plugins: [
    react(),
    tailwindcss(),
  ],

  // Configure the development server
  server: {
    // Forward API requests to our FastAPI backend
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,

        // Remove the /api prefix before forwarding
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})