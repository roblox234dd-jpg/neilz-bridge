"""Cut one long per-character take into script lines using word timestamps. usage: split.py rita"""
import sys, os, json, subprocess, re, difflib, numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from episodes.ep01.script import LINES
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'episodes/ep01'); who = sys.argv[1]; SR = 48000
x = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f'{D}/voice_src/{who}.mp3', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout, 'f4').copy()
h = SR // 100; e = np.sqrt(np.convolve(x ** 2, np.ones(h * 3) / (h * 3), 'same')[::h]); db = 20 * np.log10(e / e.max() + 1e-6); act = db > -44; seg = []; i = 0
while i < len(act):
    if act[i]:
        j = i
        while j < len(act) and act[j:j + 45].any(): j += 1
        seg.append((i / 100, j / 100)); i = j
    else: i += 1
print('len %.1f s' % (len(x) / SR), 'segments', [(round(a, 2), round(b, 2)) for a, b in seg])
from faster_whisper import WhisperModel
m = WhisperModel('small', device='cpu', compute_type='int8', cpu_threads=4); s, _ = m.transcribe(f'{D}/voice_src/{who}.mp3', language='ru', word_timestamps=True, vad_filter=False); W = [(w.start, w.end, w.word.strip()) for q in s for w in q.words]
json.dump(dict(seg=seg, words=W), open(f'{D}/voice_src/{who}.json', 'w'), ensure_ascii=False); print(' '.join(f'{w[2]}[{w[0]:.1f}]' for w in W)); print([l[0] for l in LINES if l[1] == who])
