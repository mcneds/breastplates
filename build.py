"""Build the Minecraft 26.3 datapack and both resource packs."""

import argparse
import io
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from PIL import Image

from java_geometry import apply_geometry, vertex_program


ROOT = Path(__file__).resolve().parent
BEDROCK_VERSION = [1, 0, 1]
# Material asset, Java item, equip-sound suffix, and armor points from 26.3.
MATERIALS = (
    ("leather", "leather_chestplate", "leather", 3),
    ("chainmail", "chainmail_chestplate", "chain", 5),
    ("copper", "copper_chestplate", "copper", 4),
    ("iron", "iron_chestplate", "iron", 6),
    ("gold", "golden_chestplate", "gold", 5),
    ("diamond", "diamond_chestplate", "diamond", 8),
    ("netherite", "netherite_chestplate", "netherite", 8),
)
SLOT_GROUPS = {
    "hotbar.*": [f"hotbar.{i}" for i in range(9)],
    "inventory.*": [f"inventory.{i}" for i in range(27)],
    "weapon.offhand": ["weapon.offhand"],
    "armor.chest": ["armor.chest"],
}
CHESTPLATES = "#breastplate:chestplates"
NAME = 'minecraft:custom_name="Breastplate"'


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def snbt(value):
    # Component values used here are strings and objects of strings.
    return json.dumps(value, separators=(",", ":"))


def pack_metadata(description, version):
    return {"pack": {"description": description, "min_format": version, "max_format": version}}


def equippable(asset, sound):
    return {"asset_id": asset, "equip_sound": f"minecraft:item.armor.equip_{sound}", "slot": "chest"}


def visuals(model, equipment):
    return {"minecraft:item_model": model, "minecraft:equippable": equipment}


def item_filter(item, components):
    tests = [f"{key}={snbt(value)}" for key, value in components.items()]
    return f"{item}[{','.join(tests)}]"


def data_pack():
    files = {
        "pack.mcmeta": json_text(pack_metadata("Breastplate anvil cosmetics", [121, 0])),
        "data/minecraft/tags/function/load.json": json_text({"values": ["breastplate:load"]}),
        "data/breastplate/tags/item/chestplates.json": json_text({
            "values": [f"minecraft:{item}" for _, item, _, _ in MATERIALS],
        }),
    }
    functions = "data/breastplate/function"
    modifiers = "data/breastplate/item_modifier"
    owned = "|".join(f'minecraft:item_model="breastplate:{mat}"' for mat, _, _, _ in MATERIALS)
    files[f"{functions}/load.mcfunction"] = "schedule function breastplate:scan 20t replace\n"
    scan = []
    restore_player = []
    for group, slots in SLOT_GROUPS.items():
        child = group.replace(".*", "").replace(".", "_")
        scan.append(
            f"execute as @a if items entity @s {group} {CHESTPLATES}[{NAME}|{owned}]"
            f" run function breastplate:scan/{child}"
        )
        slot_commands = []
        for slot in slots:
            args = '{slot:"' + slot + '"}'
            slot_commands.append(
                f'execute if items entity @s {slot} {CHESTPLATES}[{NAME}|{owned}]'
                f" run function breastplate:reconcile {args}"
            )
            restore_player.append(
                f"execute if items entity @s {slot} {CHESTPLATES}[{owned}]"
                f" run function breastplate:restore_slot {args}"
            )
        files[f"{functions}/scan/{child}.mcfunction"] = "\n".join(slot_commands) + "\n"
    scan.append("schedule function breastplate:scan 20t replace")
    files[f"{functions}/scan.mcfunction"] = "\n".join(scan) + "\n"
    files[f"{functions}/restore_player.mcfunction"] = "\n".join(restore_player) + "\n"

    slot = "entity @s $(slot)"
    args = '{slot:"$(slot)"}'
    reconcile = [
        f"$execute unless items {slot} {CHESTPLATES}[{NAME}]"
        f" run return run function breastplate:restore_slot {args}",
    ]
    restore = []
    for material, item, sound, _ in MATERIALS:
        base_item = f"minecraft:{item}"
        variant = f"breastplate:{material}"
        original = visuals(base_item, equippable(f"minecraft:{material}", sound))
        curved = visuals(variant, equippable(variant, sound))
        original_filter = item_filter(base_item, original)
        reconcile.append(
            f"$execute if items {slot} {original_filter}"
            f" run return run item modify {slot} {variant}/apply"
        )
        model_overrides = f'minecraft:item_model="{variant}"'
        if material == "netherite":
            # Smithing keeps component patches from the diamond input.
            diamond = visuals("breastplate:diamond", equippable("breastplate:diamond", "diamond"))
            reconcile.append(
                f"$execute if items {slot} {item_filter(base_item, diamond)}"
                f" run return run item modify {slot} {variant}/apply"
            )
            model_overrides += '|minecraft:item_model="breastplate:diamond"'
        restore.append(
            f"$execute if items {slot} {base_item}[{model_overrides}]"
            f" run return run item modify {slot} {variant}/restore"
        )
        for action, components in (("apply", curved), ("restore", original)):
            files[f"{modifiers}/{material}/{action}.json"] = json_text({
                "type": "minecraft:set_components",
                "components": components,
            })

    files[f"{functions}/reconcile.mcfunction"] = "\n".join(reconcile) + "\n"
    files[f"{functions}/restore_slot.mcfunction"] = "\n".join(restore) + "\n"
    return files


def shaded_armor(original):
    image = Image.open(io.BytesIO(original)).convert("RGBA")
    if image.size != (64, 32):
        raise ValueError(f"expected a 64x32 armor texture, got {image.size}")
    # Shade the front torso island, high on the chest. Keep the vanilla pixel
    # layout, alpha, hue, and all other faces for dyes and trim alignment.
    for y, shift in ((21, 5), (22, 10), (23, 7), (24, 2),
                     (25, -7), (26, -10), (27, -6), (28, -2)):
        for x, weight in enumerate((0.26, 0.64, 0.94, 1, 1, 0.94, 0.64, 0.26), start=20):
            red, green, blue, alpha = image.getpixel((x, y))
            scale = 1 + shift * weight / 100
            image.putpixel((x, y), (
                min(255, round(red * scale)),
                min(255, round(green * scale)),
                min(255, round(blue * scale)),
                alpha,
            ))
    buffer = io.BytesIO()
    image.save(buffer, "PNG", optimize=True)
    return buffer.getvalue()


def java_pack(client_jar, geometry=True):
    files = {"pack.mcmeta": json_text(pack_metadata("Breastplate worn armor", [97, 1]))}
    assets = "assets/breastplate"
    with ZipFile(client_jar) as vanilla:
        if geometry:
            files.update(vertex_program(vanilla))
            model = json.loads((ROOT / "models/bedrock.geo.json").read_text(encoding="utf-8"))
            bones = model["minecraft:geometry"][0]["bones"]
            torso = next(bone["cubes"] for bone in bones if bone["name"] == "body")
        for material, item, _, _ in MATERIALS:
            # Geyser needs a distinct item_model ID. Its Java definition
            # references the exact vanilla models, including trim and dye.
            files[f"{assets}/items/{material}.json"] = vanilla.read(f"assets/minecraft/items/{item}.json")
            equipment = json.loads(vanilla.read(f"assets/minecraft/equipment/{material}.json"))
            layers = equipment["layers"]
            if geometry:
                layers["humanoid"] = apply_geometry(vanilla, layers["humanoid"], material, torso, files)
                files[f"{assets}/equipment/{material}.json"] = json_text(equipment)
                continue
            layer = layers["humanoid"][0]
            namespace, _, original = layer["texture"].partition(":")
            layer["texture"] = f"breastplate:{material}"
            files[f"{assets}/equipment/{material}.json"] = json_text(equipment)
            texture = f"textures/entity/equipment/humanoid/{original}.png"
            files[f"{assets}/textures/entity/equipment/humanoid/{material}.png"] = shaded_armor(
                vanilla.read(f"assets/{namespace}/{texture}")
            )
    return files


def bedrock_pack():
    geo = json.loads((ROOT / "models/bedrock.geo.json").read_text(encoding="utf-8"))
    geometry = geo["minecraft:geometry"][0]
    geometry_id = "geometry.breastplate.curved"
    geometry["description"]["identifier"] = geometry_id
    assert (geometry["description"]["texture_width"], geometry["description"]["texture_height"]) == (64, 32)
    files = {
        "manifest.json": json_text({
            "format_version": 2,
            "header": {
                "name": "Breastplate",
                "description": "Faceted armor for anvil-renamed chestplates",
                "uuid": "cd9a4d8c-15d8-4c8b-9d4c-48b02f86e388",
                "version": BEDROCK_VERSION,
                "min_engine_version": [1, 21, 30],
            },
            "modules": [{
                "type": "resources",
                "uuid": "abd84faf-94a0-4bdb-a853-a9208079b9aa",
                "version": BEDROCK_VERSION,
            }],
        }),
        "models/entity/breastplate.geo.json": json_text(geo),
    }
    icons = {}
    mappings = {}
    for material, item, _, protection in MATERIALS:
        variant = f"breastplate:{material}"
        texture = "chain" if material == "chainmail" else material
        icons[f"breastplate.{material}"] = {"textures": f"textures/items/{material}_chestplate"}
        armor = "armor_leather" if material == "leather" else "armor"
        description = {
            "identifier": variant,
            "materials": {"default": armor, "enchanted": f"{armor}_enchanted"},
            "textures": {
                "default": f"textures/models/armor/{texture}_1",
                "enchanted": "textures/misc/enchanted_actor_glint",
            },
            "geometry": {"default": "geometry.humanoid.armor.chestplate"},
            "scripts": {"parent_setup": "variable.chest_layer_visible = 0.0;"},
            "render_controllers": ["controller.render.armor"],
        }
        player_description = {
            **description,
            "identifier": f"{variant}.player",
            "item": {variant: "query.owner_identifier == 'minecraft:player'"},
            "geometry": {"default": geometry_id},
            "scripts": {
                **description["scripts"],
                "animate": ["offset"],
            },
            "animations": {"offset": "animation.armor.chestplate.offset"},
        }
        for suffix, attachable in (("", description), (".player", player_description)):
            files[f"attachables/breastplate/{material}{suffix}.json"] = json_text({
                "format_version": "1.20.60",
                "minecraft:attachable": {"description": attachable},
            })
        options = {
            "icon": f"breastplate.{material}",
            "protection_value": protection,
            "tags": ["minecraft:is_armor", "minecraft:trimmable_armors"],
        }
        if material == "leather":
            options["dyeable"] = {"default_color": "#a06540"}
        mappings[f"minecraft:{item}"] = [{
            "type": "definition",
            "model": variant,
            "bedrock_identifier": variant,
            "display_name": "Breastplate",
            "bedrock_options": options,
            "components": {"minecraft:equippable": {"slot": "chest"}},
        }]
    files["textures/item_texture.json"] = json_text({
        "resource_pack_name": "breastplate", "texture_name": "atlas.items", "texture_data": icons,
    })
    return files, {"format_version": 2, "items": mappings}


def write_archive(path, files):
    with ZipFile(path, "w") as archive:
        for name, content in sorted(files.items()):
            archive.writestr(ZipInfo(name), content, compress_type=ZIP_DEFLATED)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client_jar", type=Path, help="Minecraft Java 26.3 client jar")
    parser.add_argument("--output", type=Path, default=ROOT / "build" / "packs")
    parser.add_argument("--flat-java", action="store_true", help="Build the Java pack with texture shading only")
    args = parser.parse_args()
    with ZipFile(args.client_jar) as client:
        version = json.loads(client.read("version.json"))
        if version["id"] != "26.3":
            parser.error(f"expected Minecraft Java 26.3, got {version['id']}")
    args.output.mkdir(parents=True, exist_ok=True)
    java = java_pack(args.client_jar, not args.flat_java)
    bedrock, mappings = bedrock_pack()
    write_archive(args.output / "breastplate-datapack.zip", data_pack())
    write_archive(args.output / "breastplate-resourcepack.zip", java)
    write_archive(args.output / "breastplate-bedrock.mcpack", bedrock)
    (args.output / "breastplate-items.json").write_text(json_text(mappings), encoding="utf-8")
    print(args.output.resolve())


if __name__ == "__main__":
    main()
