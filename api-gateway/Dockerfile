FROM nginx:1.27-alpine
RUN mkdir -p /var/cache/nginx /var/run/nginx /var/log/nginx /run \
 && chown -R nginx:nginx /var/cache/nginx /var/run/nginx /var/log/nginx /run
COPY nginx.conf /etc/nginx/nginx.conf
USER nginx
EXPOSE 80
