import React from 'react';
import {
  Activity,
  Bot,
  Droplets,
  Gauge,
  Layers,
  Lightbulb,
  Power,
  Thermometer,
  Tv,
  Users,
} from 'lucide-react';

const ICONS = {
  light: Lightbulb,
  climate: Thermometer,
  cover: Layers,
  sensor: Gauge,
  binary_sensor: Users,
  humidifier: Droplets,
  media_player: Tv,
  switch: Power,
  vacuum: Bot,
};

export default function EntityIcon({ domain, size = 18, ...rest }) {
  const Icon = ICONS[domain] || Activity;
  return <Icon size={size} {...rest} />;
}
