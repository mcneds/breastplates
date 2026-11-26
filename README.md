# Breastplates

![Java and Bedrock players wearing iron and netherite breastplates](breastplates.png)

A crossplay armor cosmetic for Minecraft Java 26.3 and Bedrock through Geyser. Rename any vanilla chestplate to **Breastplate** in an anvil to give it a curved front when worn. The item keeps its vanilla inventory and held appearance, stats, dye, trim, and enchantments. Clear the name or rename it again to restore the standard appearance.

[Download the Java and Geyser packs](https://github.com/mcneds/breastplates/releases/latest)

## Install on a server

Download and extract `breastplates-packs.zip` from the latest release.

| File | Where it goes |
| --- | --- |
| `breastplate-datapack.zip` | The active world's `datapacks/` folder, usually `world/datapacks/`. |
| `breastplate-resourcepack.zip` | For Polymer, extract this ZIP and merge its `assets/` folder into `polymer/source_assets/`. |
| `breastplate-bedrock.mcpack` | The `packs/` folder in Geyser's config directory. |
| `breastplate-items.json` | The `custom_mappings/` folder in Geyser's config directory. |

On Geyser-Fabric, the Geyser config directory is `config/Geyser-Fabric/`. Set `gameplay.enable-custom-content` to `true` in Geyser's `config.yml` and restart the server to register the items. [Geyser custom item setup](https://geysermc.org/wiki/geyser/custom-items/#loading-mappings-and-resource-packs)

For Java players, run `polymer generate-pack` in the console after copying the assets. With Polymer AutoHost enabled, Java players receive the generated pack when they join. If you host the resource pack yourself, serve the intact Java ZIP with a direct download URL and set `resource-pack` and `resource-pack-sha1` in `server.properties`. If you already serve a pack, merge the Breastplates assets into it first. [Polymer asset setup](https://polymer.pb4.eu/latest/user/resource-pack-custom-assets/)

Join and accept the resource pack. Rename a chestplate to `Breastplate`, take it into your inventory, and equip it. On Java, the curved section can cover some of the vanilla trim or enchantment glint.

## Try it in Java single-player

Put `breastplate-datapack.zip` in the save's `datapacks/` folder and `breastplate-resourcepack.zip` in the Minecraft instance's `resourcepacks/` folder. Enable the resource pack in Options → Resource Packs and reopen the world.

## Build from source

Use Python 3.11 and the Minecraft Java 26.3 client JAR from your launcher.

```sh
python -m pip install -r requirements.txt
python build.py /path/to/26.3.jar
```

The four files are written to `build/packs/`. Edit [the Blockbench model](models/bedrock.bbmodel), export it over `models/bedrock.geo.json`, and rebuild to change the worn shape.

[GitHub Actions](https://github.com/mcneds/breastplates/actions) builds the packs on pushes and pull requests. Pushing a `v*` tag publishes the bundle and the four individual files to GitHub Releases.
