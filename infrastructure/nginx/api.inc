auth_request off;
include identity.inc;
proxy_set_header Content-Type $http_content_type;
proxy_set_header X-SNR-Device-Session $http_x_snr_device_session;
proxy_set_header X-SNR-Media-Request $http_x_snr_media_request;
proxy_set_header X-SNR-Media-Proof $http_x_snr_media_proof;
proxy_set_header Range $http_range;
