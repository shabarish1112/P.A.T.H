import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';

// Inventory every locked platform variant without executing dependency code.
const lock = JSON.parse(readFileSync(new URL('../frontend/package-lock.json', import.meta.url), 'utf8'));
const inventory = {};
for (const [location, item] of Object.entries(lock.packages)) {
  if (!location) continue;
  const name = item.name || location.split('node_modules/').at(-1);
  assert(name && typeof item.version === 'string', `Incomplete locked package: ${location}`);
  inventory[`${name}@${item.version}`] = { licenses: item.license || 'UNKNOWN' };
}
assert(Object.keys(inventory).length > 0, 'Empty dependency inventory');
writeFileSync(new URL('../docs/licenses/npm.json', import.meta.url), JSON.stringify(inventory, null, 2) + '\n');
console.log(`Inventoried ${Object.keys(inventory).length} locked dependency versions.`);
