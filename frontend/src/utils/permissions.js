export const ROLE_LABELS = {
  admin: '管理员',
  member: '成员',
  guest: '访客',
};

export const ROLE_PERMISSIONS = {
  admin: ['view', 'control', 'edit', 'admin'],
  member: ['view', 'control', 'edit'],
  guest: ['view'],
};

export function permissionsFor(user) {
  if (Array.isArray(user?.permissions)) return user.permissions;
  return ROLE_PERMISSIONS[user?.role] || ROLE_PERMISSIONS.guest;
}

export function can(user, permission) {
  return permissionsFor(user).includes(permission);
}

export function roleLabel(role) {
  return ROLE_LABELS[role] || '访客';
}
