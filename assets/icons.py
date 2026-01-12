import os
from PIL import Image, ImageDraw

ICON_FILES = {}

def _draw_icon_connect(size=24):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((2, 2, size-2, size-2), outline=(58, 134, 255, 255), width=2)
    d.line((6, size//2, size-6, size//2), fill=(58, 134, 255, 255), width=2)
    d.rectangle((10, 8, size-10, size-8), outline=(58, 134, 255, 255), width=2)
    return img

def _draw_icon_disconnect(size=24):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.line((4, 4, size-4, size-4), fill=(255, 92, 138, 255), width=3)
    d.line((size-4, 4, 4, size-4), fill=(255, 92, 138, 255), width=3)
    return img

def _draw_icon_folder(size=24):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((3, 9, size-3, size-4), outline=(255, 199, 89, 255), width=2)
    d.rectangle((3, 6, size//2, 11), outline=(255, 199, 89, 255), width=2)
    return img

def _draw_icon_download(size=24):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(size//2, 5), (size//2, size-10), (size//2-5, size-15), (size//2+5, size-15)], fill=(0, 194, 168, 255))
    d.rectangle((5, size-8, size-5, size-6), fill=(0, 194, 168, 255))
    return img

def _draw_icon_read(size=24):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((5, 5, size-5, size-5), outline=(224, 224, 224, 255), width=2)
    d.line((7, 9, size-7, 9), fill=(224, 224, 224, 255), width=2)
    d.line((7, 13, size-7, 13), fill=(224, 224, 224, 255), width=2)
    d.line((7, 17, size-7, 17), fill=(224, 224, 224, 255), width=2)
    return img

def _draw_icon_delete(size=24):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((7, 8, size-7, size-6), outline=(255, 92, 138, 255), width=2)
    d.rectangle((9, 5, size-9, 9), outline=(255, 92, 138, 255), width=2)
    d.line((9, 11, size-9, size-11), fill=(255, 92, 138, 255), width=2)
    return img

def _draw_icon_create(size=24):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((5, 5, size-5, size-5), outline=(0, 194, 168, 255), width=2)
    d.line((size//2, 7, size//2, size-7), fill=(0, 194, 168, 255), width=2)
    d.line((7, size//2, size-7, size//2), fill=(0, 194, 168, 255), width=2)
    return img

def _draw_icon_update(size=24):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.arc((4, 4, size-4, size-4), start=30, end=330, fill=(58, 134, 255, 255), width=2)
    d.polygon([(size-8, 6), (size-5, 10), (size-2, 6)], fill=(58, 134, 255, 255))
    return img

def _draw_icon_keypress(size=24):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((4, 6, size-4, size-8), outline=(224, 224, 224, 255), width=2)
    d.rectangle((6, 8, size-6, size-10), outline=(224, 224, 224, 255), width=2)
    return img

def _draw_icon_cmd(size=24):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((5, 6), ">", fill=(224, 224, 224, 255))
    d.line((10, 16, size-6, 16), fill=(224, 224, 224, 255), width=2)
    return img

def _draw_icon_send(size=24):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(4, size//2), (size-6, size//2), (size-10, 6), (size-10, size-6)], fill=(58, 134, 255, 255))
    return img

def _draw_icon_info(size=24):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((3, 3, size-3, size-3), outline=(176, 176, 176, 255), width=2)
    d.text((size//2-3, 6), "i", fill=(176, 176, 176, 255))
    return img

ICON_DRAWERS = {
    "connect": _draw_icon_connect,
    "disconnect": _draw_icon_disconnect,
    "folder": _draw_icon_folder,
    "download": _draw_icon_download,
    "read": _draw_icon_read,
    "delete": _draw_icon_delete,
    "create": _draw_icon_create,
    "update": _draw_icon_update,
    "keypress": _draw_icon_keypress,
    "cmd": _draw_icon_cmd,
    "send": _draw_icon_send,
    "info": _draw_icon_info,
}

def ensure_assets(base_dir):
    icons_dir = os.path.join(base_dir, "icons")
    os.makedirs(icons_dir, exist_ok=True)
    for name, drawer in ICON_DRAWERS.items():
        path = os.path.join(icons_dir, f"{name}.png")
        if not os.path.isfile(path):
            img = drawer()
            img.save(path, format="PNG")
        ICON_FILES[name] = path
