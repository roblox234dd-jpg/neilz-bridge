# Аниме-персонаж

3D-модель по листу с деталями: каштановые волосы с хвостом и бантом, зелёные глаза, пиджак, рубашка с красной лентой, юбка в складку.

![Ракурсы](preview.png)

| Файл | Для чего |
| --- | --- |
| `viewer/character.glb` | Unity, Godot, Roblox Studio, веб |
| `character.fbx` | Unity, Unreal, Maya, Mixamo |
| `character.blend` | Blender: аниме-материалы и контуры уже настроены |
| `textures/` | Лицо, кожа, волосы, ткань, 2048×2048 |
| `viewer/` | Просмотр в браузере: `npx serve viewer` |

115 474 треугольника, 13 мешей (каждый меньше 20 000), 28 костей, рост 1,65 м.
Мимика: `Blink`, `BrowsUp`. Анимация: `Idle`, 4 секунды по кругу.

Под одеждой тело не смоделировано: только голова, шея, кисти и ноги, под юбкой шорты.

## Пересборка

```
pip install bpy scipy pillow
cd src && node textures.mjs && python hair_texture.py && python build.py
```

`textures.mjs` нужен Playwright с Chromium. Размеры и форма задаются таблицами в `build.py`.
