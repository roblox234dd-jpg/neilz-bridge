"""Render an episode: python render.py OUT.mp4 [--size 1920x1080] [--jobs 4] [--shots 01,02] [--audio mix.wav]
Every shot is one job (physics starts at its first frame); segments are joined and encoded once."""
import argparse, os, subprocess, sys, time, multiprocessing as mp
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); FPS = 24


def writer(path, w, h, crf=9, fps=FPS): return subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', str(crf), '-pix_fmt', 'yuv444p', '-threads', '1', path], stdin=subprocess.PIPE)


def worker(q, w, h, seg, k, step):
    import ctypes; ctypes.CDLL('libc.so.6').prctl(1, 15)      # stop together with the parent
    os.environ.update(LP_NUM_THREADS='1', NUMBA_NUM_THREADS='1', OMP_NUM_THREADS='1')
    from engine.stage import World; from episodes.ep01 import shots
    W = World(w, h); S = {s.id: s for s in shots.build(W)}
    while True:
        i = q.get()
        if i is None: return
        s = S[i]; t = time.time(); tmp = f'{seg}/{i}.part.mp4'; p = writer(tmp, w, h, fps=FPS / step); n = 0; F = range(-(-s.f0 // step) * step, s.f1, step)
        for _, im in W.run(s, F): p.stdin.write(im.tobytes()); n += 1
        p.stdin.close(); p.wait(); assert p.returncode == 0 and n == len(F), i; os.replace(tmp, f'{seg}/{i}.mp4'); print(f'{i} {n} frames {time.time() - t:.0f}s', flush=True)


def main():
    a = argparse.ArgumentParser(); a.add_argument('out'); a.add_argument('--size', default='1920x1080'); a.add_argument('--jobs', type=int, default=4); a.add_argument('--shots'); a.add_argument('--audio'); a.add_argument('--seg'); a.add_argument('--crf', default='17'); a.add_argument('--step', type=int, default=1); a = a.parse_args(); w, h = map(int, a.size.split('x')); seg = a.seg or f'/home/user/work/seg_{h}' + (f'_{a.step}' if a.step > 1 else ''); os.makedirs(seg, exist_ok=True)
    import json; T = json.load(open(HERE + '/episodes/ep01/timeline.json')); ids = [s['id'] for s in T]; todo = [i for i in ids if (i[:2] in a.shots.split(',') if a.shots else not os.path.exists(f'{seg}/{i}.mp4'))]; cost = {s['id']: (s['f1'] - s['f0']) * (1 + .35 * s['chars'] + 7 * (s['id'][3:] == 'split')) for s in T}; todo.sort(key=lambda i: -cost[i]); c = mp.get_context('spawn'); q = c.Queue(); [q.put(i) for i in todo + [None] * a.jobs]; P = [c.Process(target=worker, args=(q, w, h, seg, k, a.step)) for k in range(a.jobs)]; [p.start() for p in P]; [p.join() for p in P]
    if any(p.exitcode for p in P): sys.exit('render failed')
    if a.shots: return
    open(f'{seg}/list.txt', 'w').write(''.join(f"file '{i}.mp4'\n" for i in ids)); cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', f'{seg}/list.txt'] + (['-i', a.audio] if a.audio else []) + ['-c:v', 'libx264', '-preset', 'slow', '-crf', a.crf, '-pix_fmt', 'yuv420p', '-r', str(FPS)] + (['-frames:v', str(sum(s['f1'] - s['f0'] for s in T))] if a.step == 1 else []) + ['-movflags', '+faststart'] + (['-c:a', 'aac', '-b:a', '256k'] if a.audio else []) + [a.out]; subprocess.check_call(cmd)


if __name__ == '__main__': main()
