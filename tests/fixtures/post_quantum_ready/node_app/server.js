const https = require('node:https');
const server = https.createServer({ ecdhCurve: 'DEFAULT:X25519', minVersion: 'TLSv1.2' });
server.listen(8443);
