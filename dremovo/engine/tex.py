"""Procedural textures (numpy + skia)."""
import numpy as np, cv2, skia


def fbm(n=512, octaves=5, seed=0, beta=2.1, base=4):
    """tileable noise by spectral synthesis"""
    rs = np.random.RandomState(seed); f = np.fft.fftfreq(n) * n; k = np.sqrt(f[:, None] ** 2 + f[None] ** 2); a = np.where((k >= base * .5), 1 / np.maximum(k, 1) ** (beta / 2 + .5), 0); a[k > base * 2 ** octaves] = 0
    x = np.real(np.fft.ifft2(np.fft.fft2(rs.randn(n, n)) * a)); x -= x.mean(); x /= x.std(); return np.clip(x * .17 + .5, 0, 1)


def noise(): return (np.stack([fbm(512, 5, 1), fbm(512, 5, 2), fbm(512, 7, 3, 1.4, 8), fbm(512, 8, 4, .8, 16)], -1) * 255).astype(np.uint8)
