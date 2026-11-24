import { defineConfig } from 'vite';
import { resolve } from 'node:path';

// 默认把 /api 与 /media 代理到本机 Django 容器，避免开发期 CORS 与跨域 cookie 问题。
// 若设置了 VITE_API_BASE 为完整地址，则浏览器直连该地址，代理不再生效。
const backend = process.env.VITE_PROXY_TARGET || 'http://localhost:8000';

export default defineConfig({
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': { target: backend, changeOrigin: true },
      '/media': { target: backend, changeOrigin: true },
    },
  },
  preview: {
    host: '127.0.0.1',
    port: 4173,
    proxy: {
      '/api': { target: backend, changeOrigin: true },
      '/media': { target: backend, changeOrigin: true },
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: true,
    target: 'es2022',
    // 双入口：内部工作台 index.html + 申请者服务门户 applicant.html
    rollupOptions: {
      input: {
        internal: resolve(import.meta.dirname, 'index.html'),
        applicant: resolve(import.meta.dirname, 'applicant.html'),
      },
    },
  },
});
