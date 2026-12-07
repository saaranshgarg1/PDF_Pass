"""Generate multi-resolution Windows icon (assets/icon.ico) and assets/icon.png."""

from pathlib import Path
from PIL import Image, ImageDraw


def render_icon(size: int = 1024) -> Image.Image:
    """Render a crisp geometric PDF Pass emblem at high resolution."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Rounded square container with subtle vertical cobalt-to-indigo gradient
    pad = int(size * 0.06)
    radius = int(size * 0.22)
    mask = Image.new("L", (size, size), 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.rounded_rectangle(
        [pad, pad, size - pad, size - pad],
        radius=radius,
        fill=255,
    )

    grad = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grad)
    top_rgb = (37, 99, 235)      # #2563eb cobalt
    bot_rgb = (15, 118, 110)     # #0f766e deep teal
    span = max(1, (size - 2 * pad))
    for y in range(pad, size - pad):
        t = (y - pad) / span
        r = int(top_rgb[0] * (1 - t) + bot_rgb[0] * t)
        g = int(top_rgb[1] * (1 - t) + bot_rgb[1] * t)
        b = int(top_rgb[2] * (1 - t) + bot_rgb[2] * t)
        gdraw.line([(pad, y), (size - pad, y)], fill=(r, g, b, 255))

    # Subtle top-left highlight sheen
    img.paste(grad, (0, 0), mask)
    draw = ImageDraw.Draw(img)

    # Crisp inner border
    border_w = max(2, int(size * 0.015))
    draw.rounded_rectangle(
        [pad + border_w // 2, pad + border_w // 2, size - pad - border_w // 2, size - pad - border_w // 2],
        radius=radius,
        outline=(255, 255, 255, 55),
        width=border_w,
    )

    # Stylized PDF sheet silhouette (subtle translucent card behind lock)
    doc_l = int(size * 0.25)
    doc_t = int(size * 0.19)
    doc_r = int(size * 0.75)
    doc_b = int(size * 0.81)
    fold = int(size * 0.14)
    doc_poly = [
        (doc_l, doc_t),
        (doc_r - fold, doc_t),
        (doc_r, doc_t + fold),
        (doc_r, doc_b),
        (doc_l, doc_b),
    ]
    draw.polygon(doc_poly, fill=(255, 255, 255, 42), outline=(255, 255, 255, 120))
    fold_poly = [
        (doc_r - fold, doc_t),
        (doc_r - fold, doc_t + fold),
        (doc_r, doc_t + fold),
    ]
    draw.polygon(fold_poly, fill=(255, 255, 255, 85))

    # Open padlock shackle (bold white arc shifted open on the right)
    cx = int(size * 0.50)
    sh_w = int(size * 0.22)
    sh_t = int(size * 0.30)
    sh_b = int(size * 0.54)
    stroke = max(4, int(size * 0.052))

    # Draw open arc: 180 deg to 345 deg (lifted right side suggests unlocked)
    draw.arc(
        [cx - sh_w // 2, sh_t, cx + sh_w // 2, sh_b],
        start=180,
        end=342,
        fill=(255, 255, 255, 255),
        width=stroke,
    )
    # Left leg straight down into lock body
    left_x = cx - sh_w // 2 + stroke // 2
    draw.line(
        [(left_x, (sh_t + sh_b) // 2), (left_x, int(size * 0.52))],
        fill=(255, 255, 255, 255),
        width=stroke,
    )

    # Lock body (solid crisp white rounded rectangle)
    body_l = int(size * 0.32)
    body_t = int(size * 0.49)
    body_r = int(size * 0.68)
    body_b = int(size * 0.75)
    body_rad = int(size * 0.065)
    draw.rounded_rectangle(
        [body_l, body_t, body_r, body_b],
        radius=body_rad,
        fill=(255, 255, 255, 255),
    )

    # Keyhole (cobalt/teal cutout inside lock body)
    kh_cy = int(size * 0.595)
    kh_r = int(size * 0.040)
    key_color = (22, 101, 168, 255)
    draw.ellipse(
        [cx - kh_r, kh_cy - kh_r, cx + kh_r, kh_cy + kh_r],
        fill=key_color,
    )
    slot_w = int(size * 0.026)
    draw.rounded_rectangle(
        [cx - slot_w // 2, kh_cy + kh_r // 2, cx + slot_w // 2, int(size * 0.685)],
        radius=max(2, slot_w // 3),
        fill=key_color,
    )

    return img


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    assets_dir = root / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    hi_res = render_icon(1024)
    png_256 = hi_res.resize((256, 256), Image.Resampling.LANCZOS)
    png_256.save(assets_dir / "icon.png", format="PNG")

    ico_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    frames = [hi_res.resize(s, Image.Resampling.LANCZOS) for s in ico_sizes]
    frames[-1].save(
        assets_dir / "icon.ico",
        format="ICO",
        sizes=ico_sizes,
        append_images=frames[:-1],
    )
    print(f"Generated {assets_dir / 'icon.png'} and {assets_dir / 'icon.ico'}")


if __name__ == "__main__":
    main()
