import { createApp } from '../../server/http.js';

const { file, peers, port, writesPerClient } = JSON.parse(process.argv[2]);
const app = createApp({ file, peers, peerInterval: 200, demoMining: false, writesPerClient });
app.listen(port, '127.0.0.1', () => process.send(app.address().port));
