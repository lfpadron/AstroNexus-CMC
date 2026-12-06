import test from 'node:test';
import assert from 'node:assert/strict';
import { portalLinks } from '../src/lib/portal.mjs';

const config = { mode: 'DEMO', privatePortalUrl: '/acceso/', administrativePortalUrl: '/acceso/' };
test('NAV-001 default public page remains independent of backend', () => {
  assert.equal(portalLinks(config, '').available, false);
  assert.equal(portalLinks(config, '').privatePortalUrl, '/acceso/');
});
test('NAV-002 explicit loopback portal enables local review', () => {
  assert.equal(portalLinks(config, 'http://127.0.0.1:8000/portal/login/').available, true);
});
test('NAV-003 malformed external or credential-bearing local overrides fail', () => {
  for (const url of ['bad', 'http://external.example.test/portal/login/', 'http://u:p@localhost/portal/login/', 'http://localhost/portal/login/?token=synthetic', 'http://localhost/wrong/', 'javascript:alert(1)']) {
    assert.throws(() => portalLinks(config, url));
  }
});
test('NAV-004 local review option cannot pass publication gate', () => {
  assert.throws(() => portalLinks({ ...config, mode: 'PUBLICATION' }, 'http://127.0.0.1:8000/portal/login/'));
});
