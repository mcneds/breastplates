"""Encode the Blockbench breastplate front as Java armor layers."""

import io
import math
from pathlib import Path

from PIL import Image


MARKER = (39, 174, 93)
HEADER = (96, 0)
PNG_PATH = "textures/entity/equipment/humanoid"


def vertex_program(vanilla):
    path = "assets/minecraft/shaders/core/entity.vsh"
    shader = vanilla.read(path).decode()
    shader = shader.replace("#version 330", "#version 450\n"
                            "#extension GL_ARB_shader_draw_parameters : require\n"
                            "#extension GL_KHR_shader_subgroup_basic : enable\n"
                            "#extension GL_KHR_shader_subgroup_ballot : enable", 1)
    shader = shader.replace("void main() {", """#if defined(PER_FACE_LIGHTING) && defined(NO_OVERLAY)
uniform sampler2D Sampler0;
#include <breastplate:geometry.glsl>
#endif

void main() {
    vec3 position = Position;
    vec3 normal = Normal;
    vec2 uv = UV0;
#if defined(PER_FACE_LIGHTING) && defined(NO_OVERLAY)
    breastplate_geometry(Position, Normal, UV0, position, normal, uv);
#endif""", 1)
    shader = shader.replace("vec4(Position, 1.0)", "vec4(position, 1.0)")
    shader = shader.replace("_distance(Position)", "_distance(position)")
    shader = shader.replace("Light1_Direction, Normal", "Light1_Direction, normal")
    shader = shader.replace("texCoord0 = UV0;", "texCoord0 = uv;")
    shader = shader.replace("vec4(UV0, 0.0, 1.0)", "vec4(uv, 0.0, 1.0)")
    return {path: shader, "assets/breastplate/shaders/include/geometry.glsl":
            Path(__file__).with_name("java_geometry.glsl").read_text(encoding="utf-8")}


def armor_facets(torso_cubes):
    shell, *strips = torso_cubes
    x, y, z = shell["origin"]
    width, height, _ = shell["size"]
    for strip in strips:
        left, bottom, front = strip["origin"]
        w, h, d = strip["size"]
        right, top, back = left + w, bottom + h, front + d
        angle = math.radians(-strip.get("rotation", (0,))[0])
        cy = strip.get("pivot", strip["origin"])[1]
        cz = strip.get("pivot", strip["origin"])[2]
        c, s = math.cos(angle), math.sin(angle)
        # Quad order matches the Java cuboid's north-facing carrier.
        faces = {
            "north": ((right, top, front), (left, top, front),
                      (left, bottom, front), (right, bottom, front)),
            "west": ((left, top, front), (left, top, back),
                     (left, bottom, back), (left, bottom, front)),
            "east": ((right, top, back), (right, top, front),
                     (right, bottom, front), (right, bottom, back)),
        }
        for face, box in strip["uv"].items():
            u, v = box["uv"]
            du, dv = box["uv_size"]
            corners_uv = ((u + du, v), (u, v), (u, v + dv), (u + du, v + dv))
            points = []
            for (vx, vy, vz), (tu, tv) in zip(faces[face], corners_uv):
                vy, vz = cy + (vy-cy)*c - (vz-cz)*s, cz + (vy-cy)*s + (vz-cz)*c
                points.append(((vx-x)/width, (y+height-vy)/height, (z-vz)/height, tu/128, tv/64))
            yield points


def encode_png(image, mode, points=()):
    image.putpixel(HEADER, (*MARKER, mode))
    for vertex, point in enumerate(points):
        for coordinate, value in enumerate(point):
            fixed = round((value + 0.5) * 32768)
            if not 0 <= fixed <= 65535:
                raise ValueError(f"Geometry coordinate outside encoding range: {value}")
            image.putpixel((97 + vertex * 5 + coordinate, 0), (fixed >> 8, fixed & 255, 0, 255))
    buffer = io.BytesIO()
    image.save(buffer, "PNG", optimize=True)
    return buffer.getvalue()


def apply_geometry(vanilla, layers, texture_prefix, torso, files):
    result = []
    for index, layer in enumerate(layers):
        namespace, name = layer["texture"].split(":", 1)
        path = f"assets/{namespace}/{PNG_PATH}/{name}.png"
        atlas = Image.open(io.BytesIO(vanilla.read(path))).convert("RGBA")
        if atlas.size != (64, 32):
            raise ValueError(f"Expected the vanilla 64x32 layout: {path}")
        texture = f"{texture_prefix}_{index}"

        def save(name, image, mode, points=()):
            files[f"assets/breastplate/{PNG_PATH}/{name}.png"] = encode_png(image, mode, points)
            result.append({**layer, "texture": f"breastplate:{name}"})

        save(texture, atlas.resize((128, 64), Image.Resampling.NEAREST), 255)
        carrier = Image.new("RGBA", (128, 64))
        carrier.paste(atlas)
        for i, quad in enumerate(armor_facets(torso)):
            save(f"{texture}/{i}", carrier, 254, quad)
    return result
