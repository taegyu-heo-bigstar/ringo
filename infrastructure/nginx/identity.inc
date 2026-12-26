# Allowlist request headers. Never pass a caller's X-SNR-User, X-SNR-URI,
# Tailscale identity/profile headers or forwarding chain to FastAPI.
proxy_pass_request_headers off;
proxy_set_header X-SNR-User $snr_user;
proxy_set_header Origin $http_origin;
proxy_set_header Sec-Fetch-Site $http_sec_fetch_site;
