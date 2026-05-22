"""Generate ytviews.ico with multiple sizes."""
from PIL import Image, ImageDraw
from pathlib import Path


def make_frame(size: int) -> Image.Image:
    s = size
    img = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Background — rounded rect, dark blue gradient feel
    radius = max(4, s // 6)
    d.rounded_rectangle([0, 0, s - 1, s - 1], radius=radius, fill='#1e40af')

    # Inner shine strip (top highlight)
    d.rounded_rectangle([0, 0, s - 1, s // 2], radius=radius, fill='#2563eb')

    # Play triangle — centred, white
    pad = s * 0.22
    tip_x = s - pad * 0.9
    d.polygon(
        [(pad, pad * 0.75), (pad, s - pad * 0.75), (tip_x, s / 2)],
        fill='white',
    )

    # Green status dot — bottom-right
    r = max(2, s // 9)
    cx = s - r - max(2, s // 14)
    cy = s - r - max(2, s // 14)
    d.ellipse([cx - r, cy - r, cx + r, cy + r],
              fill='#22c55e', outline='white', width=max(1, s // 28))

    return img


master = make_frame(256)

out = Path(__file__).parent.parent / 'ytviews.ico'
master.save(
    out,
    format='ICO',
    sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
)
print(f'Saved {out}  ({out.stat().st_size} bytes)')

# Also save a 256-px PNG for preview / taskbar
png_out = Path(__file__).parent.parent / 'app' / 'static' / 'logo.png'
master.save(png_out, format='PNG')
print(f'Saved {png_out}')
