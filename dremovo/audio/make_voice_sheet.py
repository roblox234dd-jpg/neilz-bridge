"""Builds the copy-paste sheet for ElevenLabs: one text per voice, lines split by [long pause]."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from episodes.ep01.script import LINES
LIB = {'rita': ('Рита', 'Alina — bright, modern, and approachable', 'dVRDrbP5ULGXB94se4KZ'), 'tisha': ('Тиша', 'Oleg - Calm, Natural and Clear', 'MWyJiWDobXN8FX3CJTdE'), 'gleb': ('Глеб', 'Nester Surovy - Gravely yet Refined', 'pM78bgjPVk0JXtaEnFoj'),
       'lilya': ('Лиля', 'Lumi - Soft, Playful Storyteller', '9bbQiDlqUHxjxYDqFkA9'), 'edgar': ('Эдгар', 'Joker - Sarcastic & Insidious', '5vojJLIWK7eVoz7adG2A'), 'asya': ('Ася', 'Mila Svetlova - Russian Fairy Voice', 'RxivyypsDodFBfmDDOZF'),
       'vera': ('Вера', 'Ann Stille - Warm, Vibrant, Kind', 'xB3qDjDjDrBNDKR95urf'), 'savely': ('Савелий', 'Prince Nuri the Second', 'oKxkBkm5a8Bmrd1Whf2c'), 'host': ('Ведущий', 'Lumi - Soft, Playful Storyteller', '9bbQiDlqUHxjxYDqFkA9')}
if __name__ == '__main__':
    o, tot = ['# Озвучка, серия 1. Модель Eleven v4, язык русский\n'], 0
    for k, (n, v, i) in LIB.items():
        t = '\n[long pause]\n'.join(l[3] for l in LINES if l[1] == k); tot += len(t); o.append(f'## {n} -> {k}.mp3\nГолос: {v}\nID: {i}\n\n```\n{t}\n```\n')
    open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../episodes/ep01/VOICE_SHEET.md'), 'w').write('\n'.join(o)); print('\n'.join(o)); print('символов всего', tot)
