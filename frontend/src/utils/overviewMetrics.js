/**
 * Dashboard series helpers.
 *
 * Environment values come from the real env API/history. Water, electricity
 * and Wi-Fi meters are demo meters derived deterministically from the day,
 * current environment and device states so charts stay stable during a day
 * while still reacting to device power/room conditions.
 */

const FALLBACK_TEMP = 26;
const FALLBACK_HUMIDITY = 55;

function hashString(value) {
  let hash = 2166136261;
  for (let i = 0; i < value.length; i += 1) {
    hash ^= value.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

function mulberry32(seed) {
  let value = seed >>> 0;
  return () => {
    value += 0x6d2b79f5;
    let t = value;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const round = (value, digits = 2) => {
  const factor = 10 ** digits;
  return Math.round(value * factor) / factor;
};

const clamp = (value, min, max) => Math.min(max, Math.max(min, value));

const HOUR_LABELS = Array.from({ length: 24 }, (_, hour) => `${String(hour).padStart(2, '0')}:00`);

function daySeed(now) {
  return `${now.getFullYear()}-${now.getMonth() + 1}-${now.getDate()}`;
}

function buildWater(now, rand, residents) {
  const profile = [
    0.004, 0.003, 0.002, 0.002, 0.003, 0.012, 0.026, 0.034, 0.024, 0.012, 0.01, 0.014,
    0.022, 0.018, 0.012, 0.011, 0.014, 0.02, 0.034, 0.042, 0.038, 0.026, 0.016, 0.008,
  ];
  const hourly = profile.map((base) => round(base * (0.82 + rand() * 0.36) * residents, 4));
  const todayM3 = round(hourly.reduce((sum, value) => sum + value, 0), 3);
  const dayOfYear = Math.floor((now - new Date(now.getFullYear(), 0, 0)) / 86400000);
  const totalM3 = round(118 + dayOfYear * 0.31 + todayM3, 2);
  const peak = hourly.reduce((best, value, index) => (value > hourly[best] ? index : best), 0);
  return {
    totalM3,
    todayM3,
    hourly,
    peakHour: HOUR_LABELS[peak],
    peakM3: hourly[peak],
    status: '计量正常',
    unit: 'm³',
  };
}

function buildElectric(devices, rand) {
  const deviceList = Array.isArray(devices) ? devices : [];
  const activeDevices = deviceList.filter((device) => device?.state?.power);
  const acOn = activeDevices.filter((device) => device.typeKey === 'ac').length;
  const lightOn = activeDevices.filter((device) => device.typeKey === 'light').length;
  const socketPower = deviceList.reduce((sum, device) => {
    const power = Number(device?.state?.power_w);
    return sum + (Number.isFinite(power) && power > 0 ? power : 0);
  }, 0);

  const profile = [
    0.12, 0.1, 0.09, 0.08, 0.09, 0.12, 0.2, 0.28, 0.24, 0.2, 0.18, 0.2,
    0.23, 0.2, 0.18, 0.19, 0.22, 0.3, 0.38, 0.44, 0.4, 0.32, 0.24, 0.16,
  ];
  const deviceLoad = (acOn * 0.18 + lightOn * 0.025 + socketPower / 1000) * 0.18;
  const hourly = profile.map((base) => round((base + deviceLoad) * (0.9 + rand() * 0.2), 3));
  const todayKwh = round(hourly.reduce((sum, value) => sum + value, 0), 2);
  const currentW = Math.round(170 + acOn * 1080 + lightOn * 22 + socketPower + rand() * 60);
  const peakIndex = hourly.reduce((best, value, index) => (value > hourly[best] ? index : best), 0);
  return {
    todayKwh,
    currentW,
    cost: round(todayKwh * 0.56, 2),
    hourly,
    peakHour: HOUR_LABELS[peakIndex],
    peakKw: hourly[peakIndex],
    activeDevices: activeDevices.length,
    status: '并网正常',
    unit: 'kWh',
  };
}

function buildWifi(devices, rand) {
  const deviceList = Array.isArray(devices) ? devices : [];
  const online = deviceList.filter((device) => device?.online !== false).length;
  const connected = Math.max(online || 6, 6);
  const base = -44 - Math.round(rand() * 8);
  const series = Array.from({ length: 24 }, (_, index) => {
    const wave = Math.sin((index / 24) * Math.PI * 2 + 0.8) * 2.2;
    const dip = index >= 18 && index <= 20 ? -5 - rand() * 3 : 0;
    return Math.round(base + wave + dip + (rand() - 0.5) * 2);
  });
  const signalDbm = series[series.length - 1];
  const quality = Math.round(clamp(((signalDbm + 85) / 55) * 100, 28, 99));
  return {
    ssid: 'Zhiju-5G',
    connected,
    total: Math.max(connected, deviceList.length),
    signalDbm,
    quality,
    latencyMs: Math.round(8 + rand() * 7),
    series,
    bands: {
      fiveG: Math.min(99, quality + 4),
      twoFourG: Math.max(45, quality - 18),
    },
    status: quality >= 70 ? '信号优秀' : quality >= 45 ? '信号良好' : '信号偏弱',
  };
}

function synthSeries(base, amplitude, rand, phase = 0, points = 24, period = 24) {
  return Array.from({ length: points }, (_, index) => {
    const wave = Math.sin(((index / period) * Math.PI * 2) + phase) * amplitude;
    return round(base + wave + (rand() - 0.5) * amplitude * 0.42, 1);
  });
}

function normalizeHistory(rows) {
  if (!Array.isArray(rows)) return { temps: [], hums: [] };
  const temps = [];
  const hums = [];
  for (const row of rows) {
    const temperature = Number(row?.temperature);
    const humidity = Number(row?.humidity);
    if (Number.isFinite(temperature)) temps.push(temperature);
    if (Number.isFinite(humidity)) hums.push(humidity);
  }
  return { temps, hums };
}

function reverseLast(values, limit = 24) {
  return values.slice(-limit);
}

export function buildOverviewMetrics({ env, envHistory, devices, now = new Date() } = {}) {
  const seed = hashString(`${daySeed(now)}-overview`);
  const rand = mulberry32(seed);
  const rooms = Array.isArray(env?.rooms) ? env.rooms : [];
  const living = rooms.find((room) => room.roomName === '客厅') || rooms[0] || null;
  const temperatureNow = Number.isFinite(Number(living?.temperature))
    ? Number(living.temperature)
    : FALLBACK_TEMP;
  const humidityNow = Number.isFinite(Number(living?.humidity))
    ? Number(living.humidity)
    : FALLBACK_HUMIDITY;
  const outdoorTemp = Number.isFinite(Number(env?.outdoorTemp))
    ? Number(env.outdoorTemp)
    : round(temperatureNow + 5, 1);

  const history = normalizeHistory(envHistory);
  const historyTemps = history.temps.length >= 6 ? reverseLast(history.temps) : [];
  const historyHums = history.hums.length >= 6 ? reverseLast(history.hums) : [];
  const tempRange =
    historyTemps.length > 1 ? Math.max(...historyTemps) - Math.min(...historyTemps) : 0;
  const humRange =
    historyHums.length > 1 ? Math.max(...historyHums) - Math.min(...historyHums) : 0;
  // When the stored window is nearly flat (simulator paused), draw a gentle
  // deterministic curve around the live reading instead of a dead flat line.
  const tempSeries =
    historyTemps.length && tempRange >= 0.4
      ? historyTemps
      : synthSeries(temperatureNow, 1.9, rand, -1.5, 24);
  const humiditySeries =
    historyHums.length && humRange >= 2
      ? historyHums
      : synthSeries(humidityNow, 5.5, rand, 1.1, 24);
  const tempMin = round(Math.min(...tempSeries), 1);
  const tempMax = round(Math.max(...tempSeries), 1);
  const humMin = Math.round(Math.min(...humiditySeries));
  const humMax = Math.round(Math.max(...humiditySeries));
  const outdoorOffset = outdoorTemp - temperatureNow;
  const outdoorSeries = tempSeries.map((value) => round(value + outdoorOffset + Math.sin(value) * 0.25, 1));

  const water = buildWater(now, rand, Math.max(1, Math.min(4, Math.round((rooms.length + 2) / 4))));
  const electric = buildElectric(devices, rand);
  const wifi = buildWifi(devices, rand);

  const distribution = [
    { key: 'ac', label: '空调', value: round(electric.todayKwh * 0.38, 2), color: '#52bb83' },
    { key: 'light', label: '照明', value: round(electric.todayKwh * 0.22, 2), color: '#f0c36a' },
    { key: 'socket', label: '插座', value: round(electric.todayKwh * 0.2, 2), color: '#63b6e8' },
    { key: 'other', label: '其他', value: round(electric.todayKwh * 0.2, 2), color: '#c9b8e8' },
  ];

  const roomRows = rooms.length
    ? rooms.map((room) => ({
        roomId: room.roomId,
        name: room.roomName || `房间 ${room.roomId}`,
        temperature: Number.isFinite(Number(room.temperature)) ? Number(room.temperature) : null,
        humidity: Number.isFinite(Number(room.humidity)) ? Number(room.humidity) : null,
        illuminance: Number.isFinite(Number(room.illuminance)) ? Number(room.illuminance) : null,
        occupancy: Boolean(room.occupancy),
      }))
    : [
        {
          roomId: 0,
          name: '客厅',
          temperature: temperatureNow,
          humidity: humidityNow,
          illuminance: 650,
          occupancy: Boolean(living?.occupancy),
        },
      ];

  const powerRows = (Array.isArray(devices) ? devices : [])
    .filter((device) => device?.state?.power || Number(device?.state?.power_w) > 0)
    .map((device) => ({
      id: device.id,
      name: device.name || device.objectId,
      room: device.roomName || '未分配',
      typeKey: device.typeKey,
      powerW:
        Number(device?.state?.power_w) > 0
          ? Number(device.state.power_w)
          : device.typeKey === 'ac'
            ? 1080
            : device.typeKey === 'light'
              ? 18
              : device.typeKey === 'tv'
                ? 95
                : device.typeKey === 'dehumidifier'
                  ? 210
                  : device.typeKey === 'curtain'
                    ? 0
                    : 12,
      online: device.online !== false,
    }))
    .sort((a, b) => b.powerW - a.powerW);

  return {
    hours: HOUR_LABELS,
    water,
    electric,
    wifi,
    temperature: {
      current: round(temperatureNow, 1),
      outdoor: round(outdoorTemp, 1),
      min: tempMin,
      max: tempMax,
      series: tempSeries,
      outdoorSeries,
      unit: '°C',
    },
    humidity: {
      current: Math.round(humidityNow),
      min: humMin,
      max: humMax,
      comfortLow: 40,
      comfortHigh: 60,
      series: humiditySeries,
      unit: '%',
    },
    distribution,
    rooms: roomRows,
    powerRows: powerRows.slice(0, 6),
    updatedAt: now,
  };
}

export function formatUpdatedAt(date) {
  if (!(date instanceof Date) || Number.isNaN(date.getTime())) return '--:--';
  return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', hour12: false });
}
