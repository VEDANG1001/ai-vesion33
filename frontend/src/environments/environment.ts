export const environment = {
  production: false,
  apiBaseUrl: '/api/v1',
  wsBaseUrl: `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/voice`,
};
