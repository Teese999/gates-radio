// SPIFFS хранит полный путь в поле из 32 байт, включая завершающий ноль.
// Сохраняем тексты лицензий webpack рядом с bundle под короткими именами.
import { createHash } from 'node:crypto';
import { readdirSync, readFileSync, renameSync, writeFileSync } from 'node:fs';
import { basename, dirname, join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../build/', import.meta.url));
function files(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap(item =>
    item.isDirectory() ? files(join(dir, item.name)) : [join(dir, item.name)]);
}

for (const path of files(root).filter(name => name.endsWith('.js.LICENSE.txt'))) {
  const bundle = path.slice(0, -'.LICENSE.txt'.length);
  const digest = createHash('sha256').update(readFileSync(path)).digest('hex').slice(0, 10);
  const shortName = 'L' + digest + '.txt';
  const js = readFileSync(bundle, 'utf8');
  writeFileSync(bundle, js.replace('please see ' + basename(path), 'please see ' + shortName));
  renameSync(path, join(dirname(path), shortName));
}
for (const path of files(root)) {
  const embedded = '/' + relative(root, path).split(sep).join('/');
  if (Buffer.byteLength(embedded) > 31) throw new Error('Слишком длинный путь для SPIFFS: ' + embedded);
}
