#!/bin/sh
set -e

mkdir -p /certs

if [ -f /certs/ca.crt ] && [ -f /certs/server.crt ] && [ -f /certs/server.key ]; then
  exit 0
fi

openssl req -x509 -newkey rsa:2048 -sha256 -days 3650 -nodes \
  -keyout /certs/ca.key -out /certs/ca.crt -subj "/CN=SmartHome-CA"

openssl req -newkey rsa:2048 -sha256 -nodes \
  -keyout /certs/server.key -out /certs/server.csr -subj "/CN=mqtt"

printf "subjectAltName=DNS:mqtt,DNS:localhost,IP:127.0.0.1\n" > /certs/san.ext

openssl x509 -req -in /certs/server.csr \
  -CA /certs/ca.crt -CAkey /certs/ca.key -CAcreateserial \
  -out /certs/server.crt -days 3650 -sha256 -extfile /certs/san.ext

chmod 644 /certs/ca.crt /certs/server.crt
chmod 600 /certs/ca.key /certs/server.key
