FROM nginx:1.28-alpine
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY frontend /usr/share/nginx/html/assets
COPY frontend/index.html /usr/share/nginx/html/index.html
EXPOSE 80
