export const CAPABILITY_LABELS = {
  power: '开关',
  target_temp: '目标温度',
  current_temp: '室内温度',
  indoor_humidity: '室内湿度',
  mode: '模式',
  fan_speed: '风速',
  brightness: '亮度',
  color_temp: '色温',
  opening: '开合度',
  volume: '音量',
  input: '信号源',
  target_humidity: '目标湿度',
  current_humidity: '当前湿度',
  power_w: '功率',
  temperature: '温度',
  humidity: '湿度',
  illuminance: '光照',
  occupancy: '人体存在',
  status: '运行状态',
};

export const ENUM_LABELS = {
  cool: '制冷',
  heat: '制热',
  fan: '送风',
  auto: '自动',
  dry: '除湿',
  low: '低档',
  mid: '中档',
  high: '高档',
  hdmi1: 'HDMI 1',
  hdmi2: 'HDMI 2',
  cast: '投屏',
  on: '开',
  off: '关',
  cooling: '制冷中',
  heating: '制热中',
  maintain: '维持',
  dehumidifying: '除湿中',
  open: '已打开',
  closed: '已关闭',
  opening: '开启中',
  idle: '待机',
  cleaning: '清扫中',
  paused: '已暂停',
  returning: '回充中',
  docked: '已回到起始位',
  error: '故障',
};

export const TYPE_LABELS = {
  ac: '空调',
  light: '灯',
  curtain: '窗帘',
  dehumidifier: '除湿机',
  humidifier: '加湿器',
  tv: '电视',
  socket: '插座',
  sensor: '传感器',
  vacuum: '扫地机器人',
};

export function formatCapabilityValue(capability, value) {
  if (value === 'auto') return '自动计算';
  if (capability === 'power') return value ? '打开' : '关闭';
  if (typeof value === 'boolean') return value ? '是' : '否';
  if (typeof value === 'number') {
    const unit =
      {
        target_temp: '℃',
        current_temp: '℃',
        brightness: '%',
        opening: '%',
        volume: '%',
        target_humidity: '%',
        current_humidity: '%',
        humidity: '%',
        color_temp: 'K',
        power_w: 'W',
        illuminance: 'lx',
      }[capability] || '';
    return `${value}${unit}`;
  }
  return ENUM_LABELS[value] || String(value ?? '--');
}

export const DOMAIN_LABELS = {
  light: '灯',
  climate: '温控',
  cover: '窗帘',
  sensor: '传感器',
  binary_sensor: '二元传感器',
  humidifier: '湿度设备',
  media_player: '媒体播放器',
  switch: '开关',
  vacuum: '扫地机器人',
};

export const ATTRIBUTE_LABELS = {
  friendly_name: '友好名称',
  current_temperature: '当前温度',
  temperature: '目标温度',
  target_temp: '目标温度',
  fan_mode: '风速',
  hvac_mode: '模式',
  humidity: '湿度',
  current_humidity: '当前湿度',
  target_humidity: '目标湿度',
  brightness: '亮度（0-255）',
  brightness_pct: '亮度（%）',
  color_temp_kelvin: '色温（K）',
  current_position: '当前位置',
  volume_level: '音量（0-1）',
  source: '信号源',
  source_list: '信号源列表',
  power_w: '功率',
  status_label: '运行状态',
  battery: '电量（%）',
  coverage: '清扫覆盖率',
  cleaned_area_m2: '已清扫面积（m²）',
  total_area_m2: '可清扫面积（m²）',
  distance_m: '已行驶距离（m）',
  duration_s: '已运行时长（s）',
  progress: '任务进度',
  position: '当前位置',
  dock: '充电座',
  living_room: '所在房间',
};

export function formatEntityState(domain, state, unit = '') {
  const value = String(state ?? 'unknown');
  if (value === 'unknown') return '未知';
  if (value === 'unavailable') return '不可用';
  if (domain === 'climate') return ENUM_LABELS[value] || value;
  if (domain === 'cover') return { open: '已打开', closed: '已关闭', opening: '开启中' }[value] || value;
  if (domain === 'media_player') return value === 'on' ? '播放中' : '关闭';
  if (domain === 'binary_sensor') {
    if (value === 'on') return '有人';
    return '无人';
  }
  if (domain === 'vacuum') {
    return (
      {
        idle: '待机',
        cleaning: '清扫中',
        paused: '已暂停',
        returning: '回充中',
        docked: '已回到起始位',
        error: '故障',
      }[value] || value
    );
  }
  if (value === 'on') return '开';
  if (value === 'off') return '关';
  if (!Number.isNaN(Number(value))) return `${value}${unit || ''}`;
  return ENUM_LABELS[value] || value;
}
