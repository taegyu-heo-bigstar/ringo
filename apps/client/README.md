# Client application

The shared PC/mobile browser/PWA client uses Vanilla JS. Sources live in src/, static resources in public/. Build output is dist/ with local hls.js and generated fault definitions. Run from the repository root:

```bash
npm install --prefix apps/client
python apps/client/scripts/build.py
npm test --prefix apps/client
docker compose build gateway
```

The client is served through the existing same-origin Nginx gateway. It requires no server source during build. Direct opening of dist/index.html is not a supported deployment: API and media are provided by the gateway.
