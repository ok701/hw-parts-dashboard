import urllib.request
import json

data = json.dumps({'query': 'Find 650V SiC MOSFETs'}).encode()
req = urllib.request.Request(
    'http://localhost:8765/api/device-finder',
    data=data,
    headers={'Content-Type': 'application/json'}
)

try:
    with urllib.request.urlopen(req, timeout=60) as resp:
        print("Status:", resp.status)
        print(resp.read().decode())
except urllib.error.HTTPError as e:
    print("HTTP Error:", e.code)
    print(e.read().decode())
