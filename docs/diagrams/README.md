# Diagram

| File | Isi |
|---|---|
| `pi-system-diagram.png` | Arsitektur lengkap Pi Engineering System — 6 kategori, 5 gerbang, alur bukti (5200×3024, retina) |
| `pi-system-diagram.py` | Generator deterministik: node/edge dideklarasi eksplisit, render lewat headless Chromium |

Regenerate:

```bash
python3 docs/diagrams/pi-system-diagram.py
# butuh Chromium headless; path default ~/.cache/ms-playwright/chromium-1259/chrome-linux64/chrome
```

Tanpa layout solver: setiap koordinat di file ini adalah keputusan, sehingga diff-nya bisa direview.
