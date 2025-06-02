# Dockerfile
FROM nginx:stable-alpine

# Copy your Nginx configuration
COPY ./nginx/gateway.conf /etc/nginx/conf.d/default.conf

# Expose port 80 (where Nginx listens internally)
EXPOSE 80

# Command to run Nginx (default for nginx image)
CMD ["nginx", "-g", "daemon off;"]