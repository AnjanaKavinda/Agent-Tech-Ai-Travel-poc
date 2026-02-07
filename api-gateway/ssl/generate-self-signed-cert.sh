#!/bin/bash
# Generate Self-Signed SSL Certificate for Development/Testing
# For production, use Let's Encrypt (see README.md)

echo "🔐 Generating self-signed SSL certificate for development..."

openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout server.key \
  -out server.crt \
  -subj "/C=US/ST=State/L=City/O=Organization/CN=localhost"

if [ $? -eq 0 ]; then
  echo "✅ SSL certificate generated successfully!"
  echo "   - Certificate: server.crt"
  echo "   - Private Key: server.key"
  echo "   - Valid for: 365 days"
  echo ""
  echo "⚠️  NOTE: This is a self-signed certificate for DEVELOPMENT ONLY"
  echo "   Browsers will show a security warning."
  echo "   For production, use Let's Encrypt (see README.md)"
else
  echo "❌ Failed to generate SSL certificate"
  exit 1
fi
