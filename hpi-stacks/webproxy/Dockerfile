ARG CADDY_VERSION=2
FROM caddy:${CADDY_VERSION}-builder AS builder

RUN xcaddy build \
    --with github.com/lucaslorentz/caddy-docker-proxy/v2 \
    --with github.com/caddy-dns/desec

FROM caddy:${CADDY_VERSION}-alpine

COPY --from=builder /usr/bin/caddy /usr/bin/caddy
# patch for older Synology docker version that wouldn't let binding to low ports without capabilities
RUN apk add --no-cache libcap && setcap cap_net_bind_service=+ep /usr/bin/caddy && apk del libcap

CMD ["caddy", "docker-proxy"]