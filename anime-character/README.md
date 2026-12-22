# Моника (Doki Doki Literature Club)

Фанатская 3D-модель по листу с деталями. Не связана с Team Salvato и не одобрена ими.
Сделана с помощью генеративного ИИ. [Правила Team Salvato](https://teamsalvato.com/ip-guidelines) запрещают использовать такие изображения персонажей в фан-играх по DDLC и зарабатывать на таких работах.

![Ракурсы](preview.png)

| Файл | Для чего |
| --- | --- |
| `viewer/character.glb` | Unity, Godot, Roblox Studio, веб |
| `character.fbx` | Unity, Unreal, Maya, Mixamo |
| `character.blend` | Blender: аниме-материалы и контуры уже настроены |
| `textures/` | Лицо, кожа, волосы, ткань, 2048×2048 |
| `viewer/` | Просмотр в браузере: `npx serve viewer` |

117 274 треугольника, 13 мешей (каждый меньше 20 000), 56 костей, рост 1,64 м.
Мимика: `Blink`, `BrowsUp`. Анимации по 4 секунды по кругу: `Point` (палец вверх, рука на поясе), `Idle`, `Wave`.

Под одеждой тело не смоделировано: только голова, шея, кисти и ноги, под юбкой шорты.

## Пересборка

```
pip install bpy scipy pillow
cd src && node textures.mjs && python hair_texture.py && python build.py
```

`textures.mjs` нужен Playwright с Chromium. Размеры и форма задаются таблицами в `build.py`, позы — в `clips.py`.
