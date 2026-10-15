import { defineConfig } from 'vite';

export default defineConfig({
  base: '/frontend/dist/',
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8797',
      '/ws': { target: 'ws://127.0.0.1:8797', ws: true },
    },
  },
});
