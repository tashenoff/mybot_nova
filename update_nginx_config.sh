#!/bin/bash

# Скрипт для обновления nginx конфигурации для lonelymoon.ai

# Создаем временный файл с корректной конфигурацией
cat > /tmp/lonelymoon_nginx.conf << 'EOF'
server {
    listen 443 ssl http2;
    server_name lonelymoon.ai;

    ssl_certificate /etc/letsencrypt/live/lonelymoon.ai/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/lonelymoon.ai/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}

server {
    listen 80;
    server_name lonelymoon.ai;
    return 301 https://$host$request_uri;
}
EOF

# Копируем конфигурацию в sites-available
sudo cp /tmp/lonelymoon_nginx.conf /etc/nginx/sites-available/lonelymoon.ai

# Создаем символическую ссылку в sites-enabled если её нет
if [ ! -L /etc/nginx/sites-enabled/lonelymoon.ai ]; then
    sudo ln -s /etc/nginx/sites-available/lonelymoon.ai /etc/nginx/sites-enabled/
fi

# Проверяем конфигурацию nginx
sudo nginx -t

# Если проверка успешна, перезагружаем nginx
if [ $? -eq 0 ]; then
    sudo systemctl reload nginx
    echo "Nginx успешно перезагружен!"
else
    echo "Ошибка в конфигурации nginx!"
    exit 1
fi
