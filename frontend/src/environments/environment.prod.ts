// Set BACKEND_ORIGIN to your deployed Render backend URL (no trailing slash).
// Leave empty ('') when serving via Docker Compose / Nginx reverse proxy.
const BACKEND_ORIGIN: string = 'https://ai-vesion-1.onrender.com';

const wsOrigin = BACKEND_ORIGIN
  ? BACKEND_ORIGIN.replace(/^http/, 'ws')
  : `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}`;

export const environment = {
  production: true,
  apiBaseUrl: `${BACKEND_ORIGIN}/api/v1`,
  wsBaseUrl: `${wsOrigin}/ws/voice`,
};
