import base64, io, pathlib, sys
from PIL import Image
for path in sorted(pathlib.Path(sys.argv[1]).rglob("*.png")):
    image = Image.open(path).convert("RGB")
    image.thumbnail((420, 900))
    out = io.BytesIO()
    image.save(out, "WEBP", quality=45)
    text = base64.b64encode(out.getvalue()).decode()
    for start in range(0, len(text), 4000):
        print("PIC", path.name.replace(" ", "_"), text[start : start + 4000])
