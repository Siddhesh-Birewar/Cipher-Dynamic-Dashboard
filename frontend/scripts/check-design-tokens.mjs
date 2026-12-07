import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';

const FRONTEND_DIR = path.resolve(import.meta.dirname, '..');
const REPO_ROOT = path.resolve(FRONTEND_DIR, '..');
const SRC_DIR = path.join(FRONTEND_DIR, 'src');
const TOKENS_CSS = path.join(SRC_DIR, 'shared/design-system/tokens/tokens.css');
const TOKENS_TS = path.join(SRC_DIR, 'shared/design-system/tokens/tokens.ts');
const MANIFEST_PATH = path.join(REPO_ROOT, 'shared/design-tokens/cipher-tokens.v1.json');
const INDEX_HTML = path.join(FRONTEND_DIR, 'index.html');

const HEX_RE = /#[0-9a-fA-F]{3,8}\b/g;
const OBSOLETE_DARK_TOKENS = ['#0d131b', '#18232f', '#202d3a', "data-theme='dark'"];

const errors = [];

// 1. Verify index.html does not default to dark mode
const indexHtml = fs.readFileSync(INDEX_HTML, 'utf8');
if (/class=["'][^"']*\bdark\b/.test(indexHtml)) {
  errors.push(
    'frontend/index.html must not force class="dark" (light-mode-first per DESIGN.md).',
  );
}

// 2. Verify portable token manifest parity with tokens.css
const manifest = JSON.parse(fs.readFileSync(MANIFEST_PATH, 'utf8'));
const tokensCss = fs.readFileSync(TOKENS_CSS, 'utf8').toLowerCase();
for (const [name, hex] of Object.entries(manifest.colors.canonical)) {
  if (!tokensCss.includes(hex.toLowerCase())) {
    errors.push(
      `Canonical token "${name}" (${hex}) from cipher-tokens.v1.json is missing in tokens.css.`,
    );
  }
}
for (const obsolete of OBSOLETE_DARK_TOKENS) {
  if (tokensCss.includes(obsolete)) {
    errors.push(`Obsolete dark-theme token "${obsolete}" found in tokens.css.`);
  }
}

// 3. Scan React/TS/CSS files outside token definitions for unauthorized hardcoded hex colors
function walk(dir) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === '__tests__' || entry.name === 'node_modules') continue;
      walk(full);
    } else if (/\.(ts|tsx|css)$/.test(entry.name)) {
      if (full === TOKENS_CSS || full === TOKENS_TS) continue;
      const content = fs.readFileSync(full, 'utf8');
      const matches = content.match(HEX_RE);
      if (matches && matches.length > 0) {
        const rel = path.relative(REPO_ROOT, full);
        errors.push(
          `Hardcoded hex color(s) [${[...new Set(matches)].join(', ')}] in ${rel}; use --cipher-* CSS tokens.`,
        );
      }
    }
  }
}
walk(SRC_DIR);

if (errors.length > 0) {
  console.error(
    'CIPHER Design Token Check FAILED:\n' + errors.map((e) => `  - ${e}`).join('\n'),
  );
  process.exit(1);
}
console.log(
  'CIPHER Design Token Check PASSED (light-mode-first, 0 unauthorized hex colors, manifest parity verified).',
);
