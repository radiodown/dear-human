"""Build the posed exhibition GLB from Lian's body and costume paintings."""

from io import BytesIO
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from face_texture import bilinear, register_portrait

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools/glb_retarget"))
from make_rifle_reload import GLB, axis_rotation, quaternion  # noqa: E402

CHARACTER = ROOT / "art/characters/clone_01"
BODY = CHARACTER / "motion/glb_model_001/source/version04.glb"
PAINTINGS = CHARACTER / "concepts/turnaround_001/source"
OUTPUT = HERE.parent / "lian.glb"


def normalized(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def exhibition_pose(model):
    """Bake a relaxed standing pose, opening the stance to the frontal drawing."""
    pose = model.sample("idle.001", 0)
    nodes = model.j["nodes"]
    parents = {child: i for i, node in enumerate(nodes) for child in node.get("children", [])}
    world = model.world(pose)
    for i, node in enumerate(nodes):
        name = node["name"].split(":")[-1]
        if name in ("LeftUpLeg", "RightUpLeg"):
            spread = 3 if name == "LeftUpLeg" else -3
            parent = world[parents[i]][:3, :3]
            pose[i][1] = quaternion(np.linalg.solve(parent, axis_rotation([0, 0, 1], spread) @ world[i][:3, :3]))

    world = model.world(pose)
    skin = model.j["skins"][0]
    inverse_bind = model.read(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
    transforms = np.stack([world[joint] for joint in skin["joints"]]) @ inverse_bind
    primitive = model.j["meshes"][0]["primitives"][0]
    attrib = {name: model.read(index) for name, index in primitive["attributes"].items()}
    weighted = np.einsum("vk,vkij->vij", attrib["WEIGHTS_0"], transforms[attrib["JOINTS_0"]])
    points = np.einsum("vij,vj->vi", weighted[:, :3, :3], attrib["POSITION"]) + weighted[:, :3, 3]
    normals = normalized(np.linalg.solve(weighted[:, :3, :3].transpose(0, 2, 1), attrib["NORMAL"][:, :, None])[:, :, 0])
    points[:, 1] -= points[:, 1].min()
    joint_names = [nodes[j]["name"].split(":")[-1] for j in skin["joints"]]
    for side in ("Left", "Right"):
        leg_joints = [i for i, name in enumerate(joint_names) if name in
                      {side + s for s in ("UpLeg", "Leg", "Foot", "ToeBase", "Toe_End")}]
        leg_weight = (np.isin(attrib["JOINTS_0"], leg_joints) * attrib["WEIGHTS_0"]).sum(axis=1)
        sole = points[(leg_weight > .99) & (points[:, 1] < .09), 1].min()
        points[:, 1] -= sole * leg_weight * np.clip((.58 - points[:, 1]) / .44, 0, 1)
    return points, normals, attrib["TEXCOORD_0"], model.read(primitive["indices"]).ravel()


def cloth_texture(panel):
    """Carry the eagle's original embroidery onto the front and rear folds."""
    artwork = Image.open(PAINTINGS / "front.png").convert("RGB")
    # The right hem of the front study contains a complete gold eagle.
    crop = np.array(artwork.crop((740, 966, 845, 1101)), dtype=float)
    gold = crop[:, :, 0] - crop[:, :, 2]
    alpha = np.clip((gold - 6) / 32, 0, 1)
    emblem = Image.fromarray(np.dstack((crop, alpha * 255)).astype("uint8"))

    width, height = 768, 1024
    y, x = np.mgrid[:height, :width]
    rng = np.random.default_rng(47)
    weave = 1.0 * np.cos((x + .48 * y) * 2.0) + .8 * np.cos((x - .55 * y) * 2.5)
    grain = rng.normal(0, 1.5, (height, width))
    quilt = np.minimum(np.abs((x + y) % 48 - 24), np.abs((x - y) % 48 - 24)) < 1
    u, v = x / (width - 1), y / (height - 1)
    folds = np.sin(np.pi * (u * 10.8 + .26 * v + .1 * np.sin(v * 4)))
    field = 42 + grain + weave + 1.8 * quilt + (4 + 4 * v) * folds + 2.8 * folds**3
    cloth = np.stack([field * .99, field * .98, field * 1.04], axis=-1)

    # Woven metallic hem with a dark diamond repeat and two raised selvedges.
    band = ((y >= height - 19) & (y < height - 4)) | (x < 3) | (x >= width - 3)
    diamond = np.abs(x % 28 - 14) / 13 + np.abs(y - (height - 14)) / 9
    patina = 1 + (grain + weave) * .024 - .27 * (np.abs(diamond - .75) < .14)
    cloth[band] = (np.array([183, 149, 102]) * patina[:, :, None])[band]
    cloth[(y == height - 21) | (y == height - 5)] = [219, 188, 139]
    # Embroider in the hanging garment's vertical direction, across the UV folds.
    surface = panel[0].reshape(69, 89, 3)
    positions = bilinear(surface, u.ravel() * 88, v.ravel() * 68).reshape(height, width, 3)
    motif = np.asarray(emblem)
    for u0, u1, cx, cy in [(0, .38, .183, .285), (.64, 1, .161, .274)]:
        ex = ((positions[:, :, 0] - cx) / .057 + .5) * (motif.shape[1] - 1)
        ey = (.5 - (positions[:, :, 1] - cy) / .075) * (motif.shape[0] - 1)
        active = (u > u0) & (u < u1) & (ex >= 0) & (ex < motif.shape[1]-1) & (ey >= 0) & (ey < motif.shape[0]-1)
        rgba = bilinear(motif, ex[active], ey[active])
        amount = rgba[:, 3:4] / 255
        cloth[active] = (1 - amount) * cloth[active] + amount * rgba[:, :3]
    textile = Image.fromarray(np.uint8(np.clip(cloth, 0, 255)))
    data = BytesIO()
    textile.save(data, format="JPEG", quality=93, subsampling=0)
    return data.getvalue(), emblem


def reference_images():
    dest = HERE.parent / "images"
    dest.mkdir(exist_ok=True)
    sources = {"appearance": CHARACTER / "concepts/reference_003_3d/source/appearance.png"}
    sources.update({view: PAINTINGS / f"{view}.png" for view in ("front", "back", "left", "right")})
    for name, path in sources.items():
        with Image.open(path) as image:
            image.convert("RGB").resize((768, 1152), Image.Resampling.LANCZOS).save(
                dest / f"{name}.webp", quality=87, method=6)


def mantle(side):
    """A continuous folded panel, fitted from its shoulder clasp down to the hem.

    Rows below give cross-sections measured against the front, profile and back
    paintings. A panel wraps from the near fold around the side to the open back.
    """
    stations = np.array([0, .17, .33, .42, .53, .65, .81, 1])
    top_x = [.053, .074, .092, .098, .099, .089, .071, .045]
    top_z = [.032, .029, .014, -.003, -.021, -.039, -.050, -.054]
    top_y = [.813, .820, .810, .797, .797, .804, .814, .811]
    hem_x = [.138, .207, .251, .249, .192, .246, .197, .110]
    hem_z = [-.018, -.036, -.064, -.092, -.114, -.162, -.200, -.185]
    hem_y = [.083, .156, .219, .214, .080, .158, .111, .038]
    u, drop = np.meshgrid(np.linspace(0, 1, 89), np.linspace(0, 1, 69))

    def section(values):
        # Cubic Hermite interpolation keeps cloth normals continuous at the folds.
        slopes = np.gradient(values, stations)
        i = np.clip(np.searchsorted(stations, u, side="right") - 1, 0, len(stations) - 2)
        span = stations[i + 1] - stations[i]
        t = (u - stations[i]) / span
        values = np.array(values)
        return ((2*t**3 - 3*t**2 + 1) * values[i] + (t**3 - 2*t**2 + t) * span * slopes[i]
                + (3*t**2 - 2*t**3) * values[i + 1] + (t**3 - t**2) * span * slopes[i + 1])

    shoulder = np.stack([section(top_x), section(top_y), section(top_z)], axis=-1)
    hem = np.stack([section(hem_x), section(hem_y), section(hem_z)], axis=-1)
    xyz = shoulder * (1 - drop[:, :, None]) + hem * drop[:, :, None]
    # The textile hangs behind the upper arm and opens out along the boots.
    fall = np.sin(np.pi * drop)
    xyz[:, :, 2] -= fall * (.047 + .018 * np.sin(u * 3.7))
    xyz[:, :, 0] -= fall * .017
    crease = np.sin(u * 10.8 * np.pi + .83 * drop + .3 * np.sin(drop * 4) + side * .15) * (.002 + .011 * drop)
    xyz[:, :, 2] += crease
    xyz[:, :, 0] += crease * (.2 + .45 * np.sin(u * np.pi))
    xyz[:, :, 0] = side * xyz[:, :, 0] + .003
    xyz[:, :, 1] += side * .002 * (1 - drop)
    xyz[:, :, 2] += side * .004 * drop**2
    return cloth_grid(xyz, np.stack([u, drop], axis=-1), side)


def skirt_tail(side):
    u, drop = np.meshgrid(np.linspace(0, 1, 23), np.linspace(0, 1, 27))
    x = side * (.003 + .049 * u + drop * (.002 - .012 * u)) + .002
    y = .55 * (1 - drop) + (.133 + .040 * u + .012 * np.sin(u * np.pi)) * drop
    z = -.052 + .028 * drop - .011 * np.sin(u * np.pi * 2.3 + drop * .8) - .005 * u
    xyz = np.stack([x, y, z], axis=-1)
    uv = np.stack([.37 + .24 * u, .2 + .42 * drop], axis=-1)
    return cloth_grid(xyz, uv, side)


def cloth_grid(xyz, uv, side):
    normals = normalized(np.cross(np.gradient(xyz, axis=0), np.gradient(xyz, axis=1)) * side)
    rows, cols = xyz.shape[:2]
    grid = np.arange(rows * cols).reshape(rows, cols)
    a, b, c, d = grid[:-1, :-1], grid[:-1, 1:], grid[1:, :-1], grid[1:, 1:]
    faces = np.stack([a, c, b, b, c, d], axis=-1).reshape(-1, 3)
    if side < 0:
        faces = faces[:, ::-1]
    return xyz.reshape(-1, 3), normals.reshape(-1, 3), uv.reshape(-1, 2), faces.ravel()


def studio_shadow(parts):
    """Project the posed statue onto the floor. Higher casters have softer edges."""
    size, span = 512, 1.12
    remaining = np.ones((size, size))
    for low, high, softness, opacity in [(0, .06, 1.0, .69), (.06, .25, 4, .43),
                                         (.25, .6, 12, .28), (.6, 1.1, 23, .23)]:
        mask = Image.new("L", (size, size))
        draw = ImageDraw.Draw(mask)
        for _, _, (points, _, _, indices) in parts:
            faces = indices.reshape(-1, 3)
            mid = points[faces, 1].mean(axis=1)
            projected = points[:, [0, 2]] + points[:, 1:2] * [.28, -.22]
            xy = np.rint((projected / span + .5) * size).astype(int)
            for tri in xy[faces[(mid >= low) & (mid < high)]]:
                draw.polygon(tri.ravel().tolist(), fill=255)
        remaining *= 1 - np.asarray(mask.filter(ImageFilter.GaussianBlur(softness))) / 255 * opacity
    shadow = Image.new("RGBA", (size, size), (12, 14, 12))
    shadow.putalpha(Image.fromarray(np.uint8((1 - remaining) * 255)))
    shadow.save(HERE.parent / "images/shadow.png", optimize=True)


def image_bytes(model, image):
    view = model.j["bufferViews"][image["bufferView"]]
    start = view.get("byteOffset", 0)
    return bytes(model.bin[start:start + view["byteLength"]])


def build():
    model = GLB(BODY)
    body = exhibition_pose(model)
    albedo = image_bytes(model, model.j["images"][0])
    body, face, portrait = register_portrait(body, albedo, CHARACTER / "concepts/reference_003_3d/source/appearance.png")
    model.bin = bytearray()
    model.j = {
        "asset": {"version": "2.0", "generator": "Dear Human / Lian illustration study"},
        "scene": 0, "scenes": [{"name": "Lian", "nodes": [0]}],
        "nodes": [{"name": "Lian · CL-VS-13-047", "scale": [1.70] * 3, "children": []}],
        "meshes": [], "materials": [], "textures": [], "images": [],
        "buffers": [{}], "bufferViews": [], "accessors": [],
    }
    left_panel = mantle(1)
    cloth, emblem = cloth_texture(left_panel)
    insignia = HERE.parent / "images/insignia.webp"
    insignia.parent.mkdir(exist_ok=True)
    mark = Image.new("RGBA", emblem.size, (133, 99, 52))
    mark.putalpha(emblem.getchannel("A"))
    mark.save(insignia, lossless=True)
    for i, (name, data, roughness) in enumerate([
            ("Tactical uniform", albedo, .84), ("Embroidered mantle", cloth, .89),
            ("Lian portrait", portrait, .84)]):
        model.bin.extend(b"\0" * (-len(model.bin) % 4))
        view = len(model.j["bufferViews"])
        model.j["bufferViews"].append({"buffer": 0, "byteOffset": len(model.bin), "byteLength": len(data)})
        model.bin.extend(data)
        model.j["images"].append({"name": name, "bufferView": view, "mimeType": "image/jpeg"})
        model.j["textures"].append({"source": i})
        model.j["materials"].append({"name": name, "doubleSided": i == 1, "pbrMetallicRoughness": {
            "baseColorTexture": {"index": i}, "metallicFactor": 0, "roughnessFactor": roughness}})

    parts = [("Lian", 0, body), ("Face", 2, face), ("Mantle.L", 1, left_panel), ("Mantle.R", 1, mantle(-1)),
             ("SkirtTail.L", 1, skirt_tail(1)), ("SkirtTail.R", 1, skirt_tail(-1))]
    for name, material, (points, normals, uv, faces) in parts:
        attrs = {"POSITION": model.append(points, "VEC3"), "NORMAL": model.append(normals, "VEC3"),
                 "TEXCOORD_0": model.append(uv, "VEC2")}
        primitive = {"attributes": attrs, "indices": model.append(faces, "SCALAR", 5125), "material": material}
        model.j["nodes"][0]["children"].append(len(model.j["nodes"]))
        model.j["nodes"].append({"name": name, "mesh": len(model.j["meshes"])})
        model.j["meshes"].append({"name": name, "primitives": [primitive]})
    model.save(OUTPUT)
    studio_shadow(parts)
    print(f"{OUTPUT.name}: {OUTPUT.stat().st_size:,} bytes")


if __name__ == "__main__":
    build()
    reference_images()
