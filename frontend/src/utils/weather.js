/**
 * Derive a lightweight weather label from the home's simulated environment
 * readings (outdoor temperature, indoor humidity and illuminance). The demo
 * has no external weather provider, so the status stays deterministic and
 * updates whenever env samples change.
 */
export function weatherCondition({ outdoorTemp, humidity, illuminance } = {}) {
  const temp = Number(outdoorTemp);
  const hum = Number(humidity);
  const lux = Number(illuminance);

  if (Number.isFinite(hum) && hum >= 85) return '小雨';
  if (Number.isFinite(hum) && hum >= 75) return '多云';
  if (Number.isFinite(lux) && lux < 120) return '阴';
  if (Number.isFinite(temp) && temp >= 32) return '晴热';
  if (Number.isFinite(temp) && temp <= 8) return '晴冷';
  return '晴';
}
