import { readFile } from 'fs/promises';

import { helpEnabled } from './help.generated.js';
import { config, patchFiles } from './patches.generated.js';

export async function patchLibrary() {
  const files = [], bytes = [];
  for (const name of patchFiles) {
    let content = await readFile(name);

    files.push({ path: `/pd/app/${name}`, offset: bytes.length, length: content.length });
    for (const byte of content) bytes.push(byte);
  }
  return { manifest: { help_enabled:helpEnabled,
    onload_source: config.onload ? String.fromCharCode(...await readFile(config.onload)) : undefined, window_title: config.name, menu_visible: config.menu_visible ?? false, sidebar_visible: config.sidebar_visible ?? false, canvas_view: config.canvas_view ?? "home", files,
    examples: [{ id: 'patch-app/main', title: config.name, category: config.name,
      path: `app/${config.entry}`, description: config.description ?? '', startup: [] }],
  }, bytes };
}
