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
