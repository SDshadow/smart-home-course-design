import assert from 'node:assert/strict';
import test from 'node:test';

import {
  can,
  permissionsFor,
  roleLabel,
  ROLE_PERMISSIONS,
} from '../../src/utils/permissions.js';

test('falls back to the role matrix when the API omits permissions', () => {
  assert.deepEqual(permissionsFor({ role: 'admin' }), ROLE_PERMISSIONS.admin);
  assert.deepEqual(permissionsFor({ role: 'member' }), ROLE_PERMISSIONS.member);
  assert.deepEqual(permissionsFor({ role: 'guest' }), ROLE_PERMISSIONS.guest);
  assert.deepEqual(permissionsFor(null), ROLE_PERMISSIONS.guest);
});

test('prefers permissions returned by /api/auth/me', () => {
  assert.deepEqual(permissionsFor({ role: 'guest', permissions: ['view'] }), ['view']);
  assert.equal(can({ role: 'guest', permissions: ['view', 'control'] }, 'control'), true);
});

test('matches the documented admin/member/guest matrix', () => {
  assert.equal(can({ role: 'admin' }, 'admin'), true);
  assert.equal(can({ role: 'admin' }, 'edit'), true);
  assert.equal(can({ role: 'member' }, 'edit'), true);
  assert.equal(can({ role: 'member' }, 'admin'), false);
  assert.equal(can({ role: 'guest' }, 'view'), true);
  assert.equal(can({ role: 'guest' }, 'control'), false);
  assert.equal(can({ role: 'guest' }, 'edit'), false);
});

test('renders friendly role labels', () => {
  assert.equal(roleLabel('admin'), '管理员');
  assert.equal(roleLabel('member'), '成员');
  assert.equal(roleLabel('guest'), '访客');
  assert.equal(roleLabel('unknown'), '访客');
});
