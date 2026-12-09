import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { bindExport, receiveWorkbook, validatePackage, MAX_BYTES } from '../../../backend/static/document-export.mjs';

// A bounded ZIP directory fixture tests transport, not Excel authoring or business data.
function packageBytes() {
  const local = Buffer.alloc(30); local.writeUInt32LE(0x04034b50);
  const records = ['[Content_Types].xml', 'xl/workbook.xml', 'xl/worksheets/sheet1.xml'].map(name => {
    const text = Buffer.from(name); const entry = Buffer.alloc(46);
    entry.writeUInt32LE(0x02014b50); entry.writeUInt16LE(text.length, 28);
    return Buffer.concat([entry, text]);
  });
  const directory = Buffer.concat(records); const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50); end.writeUInt16LE(3, 8); end.writeUInt16LE(3, 10);
  end.writeUInt32LE(directory.length, 12); end.writeUInt32LE(local.length, 16);
  return Buffer.concat([local, directory, end]);
}
const origin = 'http://127.0.0.1:8080';
function response(bytes = packageBytes(), overrides = {}) {
  const result = new Response(bytes, { status: overrides.status ?? 200, headers: {
    'Content-Type': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'Content-Disposition': 'attachment; filename="lectura-documental.xlsx"',
    'X-Export-SHA256': createHash('sha256').update(bytes).digest('hex'), ...overrides.headers,
  } });
  Object.defineProperty(result, 'url', { value: overrides.url ?? origin + '/portal/documents/reports/export/' });
  Object.defineProperty(result, 'redirected', { value: overrides.redirected ?? false });
  return result;
}
test('F31-UX-004 verifies complete workbook bytes and digest', async () => {
  const result = await receiveWorkbook(response(), origin);
  assert.equal(result.size, packageBytes().length);
});
test('F31-UX-004 rejects invalid archives, truncation and invalid digest', async () => {
  for (const bytes of [Buffer.alloc(0), Buffer.from('not a workbook'), packageBytes().subarray(0, 60)]) {
    assert.equal(validatePackage(bytes), false);
    await assert.rejects(receiveWorkbook(response(bytes), origin));
  }
  await assert.rejects(receiveWorkbook(response(undefined, { headers: { 'X-Export-SHA256': '0'.repeat(64) } }), origin));
});
test('F31-UX-004 denies revoked authorization, HTML, redirects and foreign origins', async () => {
  for (const override of [{ status: 403 }, { status: 500 }, { headers: { 'Content-Type': 'text/html' } },
    { headers: { 'Content-Disposition': 'inline' } }, { redirected: true }, { url: 'https://invalid.example.test/' }]) {
    await assert.rejects(receiveWorkbook(response(undefined, override), origin));
  }
});
test('F31-UX-004 cancels oversized response without claiming success', async () => {
  await assert.rejects(receiveWorkbook(response(Buffer.alloc(MAX_BYTES + 1)), origin));
});
test('F31-UX-004 interrupted response fails closed', async () => {
  const result = response();
  Object.defineProperty(result, 'body', { value: new ReadableStream({ start(controller) { controller.error(new Error('interrupted')); } }) });
  await assert.rejects(receiveWorkbook(result, origin));
});

async function ui(run) {
  const previous = Object.fromEntries(['document', 'location', 'FormData', 'fetch'].map(key => [key, globalThis[key]]));
  const message = { textContent: 'Resultado anterior', role: 'status', setAttribute(key, value) { this[key] = value; } };
  const button = { disabled: false }; let downloads = 0; let requests = 0;
  const form = new EventTarget();
  form.querySelector = selector => selector === 'button[type="submit"]' ? button : message;
  form.getAttribute = () => null;
  form.checkValidity = () => true;
  form.setAttribute = (key, value) => { form[key] = value; };
  form.removeAttribute = key => { delete form[key]; };
  globalThis.document = { body: { append() {} }, createElement: () => ({ click() { downloads++; }, remove() {} }) };
  globalThis.location = new URL(origin + '/portal/documents/reports/export/');
  globalThis.FormData = class { constructor(source) { assert.equal(source, form); } };
  let answer = () => Promise.resolve(response());
  globalThis.fetch = (...args) => { requests++; return answer(...args); };
  bindExport(form);
  const submit = () => form.dispatchEvent(new Event('submit', { cancelable: true }));
  const settled = async () => {
    for (let i = 0; i < 100 && button.disabled; i++) await new Promise(resolve => setTimeout(resolve, 5));
    assert.equal(button.disabled, false);
    assert.equal(form['aria-busy'], undefined);
  };
  try { await run({ form, message, button, submit, settled, answer: fn => { answer = fn; }, requests: () => requests, downloads: () => downloads }); }
  finally {
    for (const [key, value] of Object.entries(previous)) {
      if (value === undefined) delete globalThis[key]; else globalThis[key] = value;
    }
  }
}
test('F31-UX-004/005 first and second success clear previous result and announce current result', async () => ui(async x => {
  for (let i = 0; i < 2; i++) {
    x.submit(); assert.equal(x.message.textContent, 'Generando reporte Excel…');
    await x.settled(); assert.equal(x.message.textContent, 'Reporte Excel generado correctamente.');
    assert.equal(x.message.role, 'status');
  }
  assert.equal(x.downloads(), 2);
}));
test('F31-UX-005 success then error never retains success; error then success recovers', async () => ui(async x => {
  x.submit(); await x.settled();
  x.answer(async () => response(undefined, { status: 403 }));
  x.submit(); await x.settled();
  assert.match(x.message.textContent, /^No se pudo/); assert.equal(x.message.role, 'alert');
  x.answer(async () => response()); x.submit(); await x.settled();
  assert.equal(x.message.textContent, 'Reporte Excel generado correctamente.');
}));
test('F31-UX-005 double click only sends one request and keeps control recoverable', async () => ui(async x => {
  let finish; x.answer(() => new Promise(resolve => { finish = resolve; }));
  x.submit(); x.submit(); assert.equal(x.requests(), 1); assert.equal(x.button.disabled, true);
  finish(response()); await x.settled(); assert.equal(x.downloads(), 1);
}));
test('F31-UX-005 network failure recovers control and preserves selected inputs', async () => ui(async x => {
  x.form.selectedFilters = { version: 'synthetic-version' };
  x.answer(async () => { throw new TypeError('network'); });
  x.submit(); await x.settled();
  assert.match(x.message.textContent, /^No se pudo/);
  assert.deepEqual(x.form.selectedFilters, { version: 'synthetic-version' });
  assert.equal(x.downloads(), 0);
}));
test('F31-UX-005 invalid form does not clear earlier result or issue a request', async () => ui(async x => {
  x.form.checkValidity = () => false; x.submit();
  assert.equal(x.message.textContent, 'Resultado anterior'); assert.equal(x.requests(), 0);
}));
