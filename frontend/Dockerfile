FROM alpine:3.20

WORKDIR /app
COPY frontend/ /app

CMD ["sh", "-c", "rm -rf /srv/frontend/* && cp -R /app/. /srv/frontend && tail -f /dev/null"]
