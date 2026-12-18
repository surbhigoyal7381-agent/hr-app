Browser gate for AC-37 / AC-39 (slice 186). Made-up people on `test_site` of the a176 stack only.
1. In the bench container: `env/bin/python gate_fixture.py` (builds the a095 people, three slips with notes at status 0/1/2, a random password, writes /tmp/gate186.json).
2. `bench serve --port 8000` in the container, plus an nginx container on the same network that sets `Host: test_site` and publishes 127.0.0.1:18186.
3. Copy /tmp/gate186.json into `$GATE_DIR`, then `GATE_DIR=... node cdp186.mjs both` (headless Chrome over the DevTools protocol, one sample per animation frame, throttled and fast runs).
4. Remove the proxy and the web process afterwards. No password is kept in the repo.
