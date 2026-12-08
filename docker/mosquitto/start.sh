#!/bin/sh
set -e

mkdir -p /tmp/mosquitto

: "${MQTT_USERNAME:=smarthome}"
: "${MQTT_PASSWORD:=smarthome}"

# Demo credentials are generated at container start; change them via .env.
rm -f /tmp/mosquitto/passwd
mosquitto_passwd -b -c /tmp/mosquitto/passwd "$MQTT_USERNAME" "$MQTT_PASSWORD"

cat > /tmp/mosquitto/acl <<EOF
user $MQTT_USERNAME
topic readwrite smarthome/#
topic readwrite homeassistant/#
EOF

chown -R mosquitto:mosquitto /tmp/mosquitto
chmod 700 /tmp/mosquitto
chmod 600 /tmp/mosquitto/passwd /tmp/mosquitto/acl

chown -R mosquitto:mosquitto /mosquitto/certs
chmod 600 /mosquitto/certs/ca.key /mosquitto/certs/server.key
chmod 644 /mosquitto/certs/ca.crt /mosquitto/certs/server.crt

exec mosquitto -c /mosquitto/config/mosquitto.conf
