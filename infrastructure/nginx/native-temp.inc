# A native service account must not need access to system Nginx directories.
client_body_temp_path runtime/body;
proxy_temp_path runtime/proxy;
fastcgi_temp_path runtime/fastcgi;
uwsgi_temp_path runtime/uwsgi;
scgi_temp_path runtime/scgi;
