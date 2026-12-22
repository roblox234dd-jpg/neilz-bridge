"""ElevenLabs TTS with character timestamps (key is injected by the network proxy). usage: tts.py MODEL TAKE [ids...]"""
import sys, os, json, base64, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from episodes.ep01.script import LINES, VOICES
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'episodes/ep01/voice')
model, take, ids = sys.argv[1], sys.argv[2], sys.argv[3:]


def one(l):
    i, who, _, tts = l; f = f'{OUT}/{i}_{take}'
    if os.path.exists(f + '.mp3'): return i, 'skip', 0, 0
    body = json.dumps(dict(text=tts, model_id=model, language_code='ru')).encode()
    for k in range(4):
        try:
            r = urllib.request.urlopen(urllib.request.Request(f'https://api.elevenlabs.io/v1/text-to-speech/{VOICES[who]}/with-timestamps?output_format=mp3_44100_128', body, {'Content-Type': 'application/json', 'User-Agent': 'python'}), timeout=60)
            d = json.load(r); open(f + '.mp3', 'wb').write(base64.b64decode(d['audio_base64'])); json.dump(d['alignment'], open(f + '.json', 'w'), ensure_ascii=False)
            return i, 'ok', int(r.headers.get('character-cost') or 0), d['alignment']['character_end_times_seconds'][-1]
        except urllib.error.HTTPError as e:
            t = e.read().decode()[:300]
            if e.code == 429: time.sleep(3 + 3 * k); continue
            return i, f'HTTP {e.code} {t}', 0, 0
    return i, 'busy', 0, 0


tot = 0
with ThreadPoolExecutor(2) as ex:
    for r in ex.map(one, [l for l in LINES if not ids or l[0] in ids]): print(*r, flush=True); tot += r[2]
print('credits', tot)
