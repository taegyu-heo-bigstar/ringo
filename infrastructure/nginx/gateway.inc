index index.html;
client_max_body_size 128k;
add_header Cache-Control "no-store" always;
add_header X-Content-Type-Options "nosniff" always;
add_header Referrer-Policy "no-referrer" always;
add_header X-Frame-Options "DENY" always;
add_header Content-Security-Policy "default-src 'self'; script-src 'self'; worker-src 'self' blob:; media-src 'self' blob:; img-src 'self' blob: data:; style-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'" always;
add_header Permissions-Policy "camera=(self), microphone=()" always;
auth_request /_snr_authorize;

location ^~ /internal/ { return 404; }
location = /_snr_authorize {
    internal;
    auth_request off;
    proxy_pass http://ringo_api/internal/access;
    proxy_method GET;
    proxy_pass_request_body off;
    include identity.inc;
    proxy_set_header Content-Length "";
    proxy_set_header X-SNR-URI $request_uri;
}
location /api/v1/ {
    include api.inc;
    proxy_pass http://ringo_api/api/v1/;
}
location /streams/secure/ {
    include api.inc;
    proxy_pass http://ringo_api/streams/secure/;
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 30s;
}
location /streams/hls/ {
    absolute_redirect off;
    proxy_pass http://127.0.0.1:8888/;
    proxy_pass_request_headers off;
    proxy_set_header Cookie $http_cookie;
    proxy_set_header Range $http_range;
    proxy_http_version 1.1;
    proxy_buffering off;
    proxy_request_buffering off;
    proxy_cache off;
    proxy_read_timeout 60s;
    # MediaMTX cookie-check redirects must stay under the authenticated prefix.
    proxy_redirect ~^(/live/.*)$ /streams/hls$1;
    proxy_redirect ~^https?://127\.0\.0\.1:8888(/live/.*)$ /streams/hls$1;
    proxy_cookie_path ~^(/live/.*)$ /streams/hls$1;
    proxy_hide_header Access-Control-Allow-Origin;
    proxy_hide_header Cache-Control;
}
location /node_modules/ { return 404; }
location = /package.json { return 404; }
location = /package-lock.json { return 404; }
location ~ /\. { return 404; }
location / { try_files $uri $uri/ =404; }
