types {
    text/html html;
    text/css css;
    application/javascript js;
    application/manifest+json json;
    image/png png;
    image/svg+xml svg;
}
default_type application/octet-stream;
server_tokens off;

# Only the authenticated Serve transport supplies an identity. TCP is for
# development only, even if the caller sends every Tailscale/SNR header.
map $remote_addr $snr_user {
    default "";
    ~^unix: $http_tailscale_user_login;
}

# MediaMTX's optional HTTP callback is never served by the browser gateway.
server {
    listen 127.0.0.1:8001;
    access_log off;
    location = /internal/rtsp-auth {
        if ($request_method != POST) { return 403; }
        proxy_pass_request_headers off;
        proxy_set_header Content-Type $http_content_type;
        proxy_set_header Origin $http_origin;
        proxy_set_header Sec-Fetch-Site $http_sec_fetch_site;
        proxy_pass http://ringo_api/internal/rtsp-auth;
    }
    location / { return 404; }
}
