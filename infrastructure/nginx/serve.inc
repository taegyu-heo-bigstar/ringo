# The only remote entry point is a private socket owned by the service.
# Serve removes client identity headers and sets the verified tailnet login.
upstream ringo_api { server unix:/run/ringo-api/api.sock; }
include http.inc;
server {
    listen unix:/run/ringo-serve/private/ingress.sock;
    server_name localhost;
    include gateway.inc;
    location /streams/webrtc/ { return 403; }
}
