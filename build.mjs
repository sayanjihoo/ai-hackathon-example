import { copyFile, cp, mkdir } from 'node:fs/promises';

await mkdir('dist', { recursive: true });
await cp('public', 'dist', { recursive: true });
await Promise.all([
  copyFile('node_modules/@wllama/wllama/esm/index.js', 'dist/engine.mjs'),
  copyFile('node_modules/@wllama/wllama/esm/wasm/wllama.wasm', 'dist/engine.wasm'),
  copyFile('node_modules/@wllama/wllama-compat/wasm/wllama.wasm', 'dist/compat.wasm'),
  copyFile('node_modules/@wllama/wllama/LICENCE', 'dist/wllama-license.txt')
]);
