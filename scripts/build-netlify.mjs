import { copyFile, cp, mkdir } from 'node:fs/promises';

const publishDirectory = new URL('../netlify-dist/', import.meta.url);
const repo = new URL('../', import.meta.url);

await mkdir(new URL('data/', publishDirectory), { recursive: true });
await Promise.all([
  copyFile(new URL('index.html', repo), new URL('index.html', publishDirectory)),
  cp(new URL('ui/', repo), new URL('ui/', publishDirectory), { recursive: true }),
  cp(new URL('data/fileJs/', repo), new URL('data/fileJs/', publishDirectory), { recursive: true }),
  copyFile(
    new URL('data/truc_bach_boundary.geojson', repo),
    new URL('data/truc_bach_boundary.geojson', publishDirectory),
  ),
]);
