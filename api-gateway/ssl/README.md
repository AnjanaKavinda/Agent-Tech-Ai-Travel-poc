# SSL Certificate Directory

This directory contains SSL certificates for HTTPS support in the API Gateway.

## Development/Testing Setup

For local development, generate a self-signed certificate:

**Windows:**
```powershell
cd api-gateway/ssl
.\generate-self-signed-cert.ps1
```

**Linux/Mac:**
```bash
cd api-gateway/ssl
chmod +x generate-self-signed-cert.sh
./generate-self-signed-cert.sh
```

⚠️ **Important**: Self-signed certificates will trigger browser security warnings. This is normal for development.

## Production Setup with Let's Encrypt

For production deployments, use Let's Encrypt for free, trusted SSL certificates:

### 1. Install Certbot

**Ubuntu/Debian:**
```bash
sudo apt update
sudo apt install certbot
```

**CentOS/RHEL:**
```bash
sudo yum install certbot
```

**macOS:**
```bash
brew install certbot
```

### 2. Generate Certificate

```bash
sudo certbot certonly --standalone -d yourdomain.com -d www.yourdomain.com
```

This will create certificates at:
- Certificate: `/etc/letsencrypt/live/yourdomain.com/fullchain.pem`
- Private Key: `/etc/letsencrypt/live/yourdomain.com/privkey.pem`

### 3. Copy Certificates to Docker Volume

```bash
sudo cp /etc/letsencrypt/live/yourdomain.com/fullchain.pem ./server.crt
sudo cp /etc/letsencrypt/live/yourdomain.com/privkey.pem ./server.key
sudo chmod 644 server.crt
sudo chmod 600 server.key
```

### 4. Auto-Renewal

Let's Encrypt certificates expire after 90 days. Set up auto-renewal:

```bash
# Test renewal
sudo certbot renew --dry-run

# Add to crontab (runs twice daily)
echo "0 0,12 * * * root certbot renew --quiet && cp /etc/letsencrypt/live/yourdomain.com/*.pem /path/to/api-gateway/ssl/" | sudo tee -a /etc/crontab
```

### 5. Update Nginx Configuration

In `api-gateway/nginx.conf`, update the HTTPS server block:

```nginx
server {
  listen 443 ssl http2 default_server;
  server_name yourdomain.com www.yourdomain.com;
  
  ssl_certificate     /etc/nginx/ssl/server.crt;
  ssl_certificate_key /etc/nginx/ssl/server.key;
  # ... rest of configuration
}
```

### 6. Enable HTTPS Redirect

Uncomment the redirect in the HTTP server block:

```nginx
server {
  listen 80 default_server;
  location / { return 301 https://$host$request_uri; }  # Uncomment this
}
```

## Security Best Practices

1. **Never commit certificates to Git**
   - Already in `.gitignore`: `*.crt`, `*.key`, `*.pem`

2. **Set proper permissions**
   ```bash
   chmod 644 server.crt  # Certificate can be world-readable
   chmod 600 server.key  # Private key should be restricted
   ```

3. **Use strong ciphers**
   - Already configured in `nginx.conf`
   - Uses TLSv1.2 and TLSv1.3 only
   - Strong cipher suites

4. **Monitor certificate expiration**
   - Let's Encrypt: 90 days
   - Self-signed: 365 days (as configured)

## Testing HTTPS

After generating certificates and starting services:

```bash
# Test HTTPS endpoint
curl -k https://localhost:8443/healthz

# Test HTTP to HTTPS redirect (if enabled)
curl -I http://localhost:8080/healthz
```

## Troubleshooting

**Error: "SSL certificate verify failed"**
- Expected for self-signed certs
- Use `-k` flag with curl: `curl -k https://...`
- In browser: Click "Advanced" → "Proceed anyway"

**Error: "No such file or directory: /etc/nginx/ssl/server.crt"**
- Certificates not generated yet
- Run the generation script first
- Verify files exist: `ls -la api-gateway/ssl/`

**Error: "Permission denied"**
- Check file permissions: `ls -l server.key`
- Should be readable by nginx user: `chmod 644 server.crt && chmod 600 server.key`
