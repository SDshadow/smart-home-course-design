// device_state_logs records commanded capabilities (plus string `status`), not
// passive sensor values such as current_temp/current_humidity. Choose numeric,
// writable capabilities so the curve has real log points to plot.
export function historyCapability(device) {
  if (device.typeKey === 'ac') return 'target_temp';
  if (device.typeKey === 'dehumidifier') return 'target_humidity';
  if (device.typeKey === 'light') return 'brightness';
  if (device.typeKey === 'curtain') return 'opening';
  return null;
}
