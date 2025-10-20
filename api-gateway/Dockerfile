# api-gateway/Dockerfile
FROM nginx:1.27-alpine

# Make runtime dirs and own them
RUN mkdir -p /var/cache/nginx /var/run/nginx /var/log/nginx /run \
 && chown -R nginx:nginx /var/cache/nginx /var/run/nginx /var/log/nginx /run

COPY nginx.conf /etc/nginx/nginx.conf

USER nginx
EXPOSE 80
# default CMD from base image: nginx -g 'daemon off;'
