# FIGDEN Motion Studio Pro

One Blender add-on to add characters, dress them and animate them, mostly by clicking pictures. Blender 4.3 or newer.

## Install

1. Get `figden_motion_studio_pro-1.13.1.zip` (or run `python build.py` to make it in `dist/`).
2. In Blender: **Edit → Preferences → Add-ons → menu → Install from Disk**, choose the ZIP and enable **FIGDEN Motion Studio Pro**.
3. In the 3D Viewport press **N** and open the **FIGDEN Studio** tab.

If an older version is installed, remove it first and restart Blender.

**Two different add-ons carry the name FIGDEN Motion Studio Pro.** This one is version 1.13.1, needs only this ZIP and has the **FIGDEN Studio** tab. The other is the V4 test version on the `feature/pro-*` branches, in the folder `figden_motion_studio`. They have separate folders and commands and can be installed together. Remove older versions of this add-on (1.0 to 1.12, also named FIGDEN Motion Studio or FIGDEN Studio Easy) before you install this one. Characters and clothes in older scenes still work; choose the character again in the **Character** panel.

## Quick start

1. **Characters**: click a portrait. The character arrives rigged and dressed.
2. **Animate**: click **Walk**, **Afro Dance** or any other motion. It plays straight away.
3. **Wardrobe**: click clothes to put them on, click again to take them off.

When the first character arrives, Blender's untouched starting cube is hidden, the view turns to the character and Solid view becomes Material Preview.

To use your own character instead, select it and click the eyedropper in **Character**. If it has no skeleton, the first motion or garment you click rigs it for you. The mesh should stand upright and face the front view.

## What it does

| Panel | Features |
| --- | --- |
| Character | Choose any character, auto-rig a mesh, correct bone recognition |
| Characters | 12 rigged people with realistic photographic faces, real hair, 6 expressions, automatic blinking and a talking mouth |
| Create a Person | New faces without end, any age from 2 to 95, face parts, make-up, body and limbs |
| My Characters and Props | Add a character pack you own: the ZIP as downloaded, or an FBX, GLB, OBJ or BLEND file |
| Scenery | Palm, cabin, hut, tree, bush, rocks, show stage and ground |
| Animate | 291 one-click motions in 12 groups: walks, dance, African dance, hip-hop, gestures, emotions, rest, music, sport, fight, work, action. Type a word to find one |
| Ready-Made Scenes | 11 complete scenes, or type your own: `walk 4, wave, dance 10 seconds, bow` |
| Wardrobe | 141 complete outfits (109 for women, 90 for men, many for both) in 8 groups and 218 single garments, cut to fit whoever wears them, with cloth physics |
| Sequence | Chain motions with crossfades |
| Motion Capture | Import BVH or FBX, or copy animation from another rig |
| Pose and IK | IK handles, IK/FK switching, pose keying |
| Help | Opens the manual that is inside the add-on, and copies a support report (versions and the last error, no file or folder names) |

**Tips**

- Set **Music BPM** (Animate → Motion Settings) to the tempo of your track. Dance and hip-hop motions follow it.
- Switch **Play Now** to **Add to Sequence** to build a performance one click at a time.
- Turn on **Move Forward** in Motion Settings to walk through the scene instead of on the spot.
- **Fast** playback runs at full speed without calculating cloth physics, the thickness of fabric, or subdivision. Renders still use thickness and subdivision. Click **Bake Cloth Physics** to see the physics at full speed and to have it in your render. Clothes that are not baked simply follow the body.
- **Live Cloth** calculates physics while playing. It is much slower, and has to play from the first frame.
- **Create a Person** makes new people without end. **Add a New Person** adds a man, woman or child nobody has seen before; **New Face** turns the chosen character into someone new. Every person has a **Face Number**: the same character, number, Heritage and Variety always give the same person. **Change Only ...** renews one tab and keeps the rest.
- **Choose parts of the face**: the Face, Eyes, Nose, Mouth and Ears tabs have ready-made shapes, for example a button nose, almond eyes or full lips. One click changes that part and nothing else; the sliders below fine-tune it. **Make-Up** has 11 looks, plus lipstick, eye shadow, blush, eyeliner, freckles and a beauty spot with your own colours. The magnifying glass moves the view to the face and turns on Material Preview, which is needed to see skin and make-up.
- **Age** (top of Create a Person) shows the same person at any age from 2 to 95: height, build, face, wrinkles and hair colour. The buttons Toddler to Old also fit the clothes and the motion again; after moving the slider, click **Fit Clothes and Motion**.
- **Limbs** changes hands, fingers, thumbs, feet, toes, arms, legs, neck and head size, and grows claws, with 16 sliders and 15 ready-made shapes such as Long Fingers, Cartoon or Giant. The skeleton changes too, so all motions keep working. After moving a slider, click **Fit Clothes and Motion**.
- By hand there are 61 face sliders, 4 for the body plus height, a mix of African, Asian and European features, masculine and feminine, 25 skins with a skin tone slider, 21 hairstyles, 4 beards, 5 pairs of glasses, and hair and eye colours. After changing the body by hand, click **Fit Clothes and Motion**. **Save** keeps a person, with clothes, for all your projects.
- **Keep Hands Out of Body** (Motion Settings) lets hands and arms rest on the body and clothes instead of sinking in. The body is measured when you click a motion, so click it again after changing clothes. Cloth that swings, imported motion and hand-made poses are not corrected.
- **Motion Speed** sets how quickly the character moves. Click the motion again after changing it. Leave it at 1 when a dance has to match the BPM of your track.

## Your own characters

**My Characters → Add Character Pack** turns a pack into a page of portraits. Click one to add it, rigged and ready to animate. While reading the pack, the add-on:

- opens ZIPs inside the ZIP, and keeps one copy when the same character comes with and without a skeleton;
- reconnects textures whose stored path points to the artist's computer, matching them by name;
- rigs characters that have no skeleton, and separates files that hold a whole crowd;
- straightens rigs that are stored facing sideways, and corrects the size.

Processed characters are kept in Blender's data folder on your computer, so the original ZIP is only needed once. The add-on contains no characters from other people's packs. Check the licence of a pack before you publish work made with it.

Houses, trees and vehicles become props instead of people. RAR files open with the archive tool that macOS and Windows 10 or newer already have. Use **Licence not noted yet** to record who made a pack and what its licence allows.

## Scenery

**Scenery** adds a coconut palm, cabin, thatched hut, tree, bush, rocks, show stage and lawn. They are modelled by `scenery.py`, from no outside asset.

## Your own clothing

**Wardrobe → My Own Clothing** fits clothing you own. Import an FBX, OBJ, GLB or BLEND file, or select meshes in the scene. Tops go to the upper body and trousers and skirts to the lower body, judged by name and shape. If it guesses wrong, choose the type yourself.

## Limits

- Clothes are simplified: no buttons, zips or stitching, and patterns show in Material Preview or Rendered view, not Solid view.
- Clothes do not collide with hands and forearms, or with each other. Very fast or extreme poses can still show some clipping.
- Children's and men's wear use the same catalogue; every garment adapts to the body.
- Characters in My Characters keep the clothes that are part of their model. New clothes go over them, which suits hats and shoes best. A character modelled in underwear can wear anything, though layered suits fit less neatly on very muscular bodies.
- Automatic rigging makes no finger bones, and needs an upright, two-armed, two-legged character.
- Faces, blinking and talking work on the 12 included characters only. The talking mouth is generic, not lip-sync to a recording.
- Generated Rigify control rigs are not supported. IK needs simple two-bone limbs, so MPFB's Default rig cannot use it.
- Motions are generated in code. They are clean starting points, not motion capture.

## Add your own

A garment is one line in `styles.py`:

```python
add('RED_TEE', 'Red Tee', 'TOP', 'MW', RED, ease=30, sleeve=.36, hem=-.04, collar=RIB)
```

A motion is one function in `moves.py`:

```python
@motion('Nod Slowly', 'GESTURE', seconds=2.0, info='Slow yes')
def nod_slowly(u, A):           # u = time in cycles, A = intensity
    p = Pose()
    p.head = (10 * A * wave(u), 0, 0)
    return p
```

## Development

| File | Purpose |
| --- | --- |
| `__init__.py` | Settings, operators, panels |
| `cast.py`, `characters.npz`, `faces/` | Characters, face pictures and expressions |
| `styles.py`, `wardrobe.py` | Clothes catalogue, tailoring and cloth physics |
| `motions.py`, `moves.py`, `solver.py` | Motions and how they reach any skeleton |
| `quick.py`, `sequence.py` | Scenes from words, sequencing |
| `rigmap.py`, `rigging.py`, `controls.py` | Bone recognition, auto-rig, IK |
| `contact.py` | Keeps hands and forearms out of the body |
| `shaping.py`, `shapes.npz` | Create a Person: face, body and colour sliders, saved people |
| `scenery.py` | The built-in scenery |
| `library.py` | My Characters: reading, repairing and storing character packs |
| `retarget.py` | BVH/FBX import and retargeting |

Tests and the character builder need the `bpy` module and an [MPFB](https://github.com/makehumancommunity/mpfb2) checkout:

```
pip install bpy
export MPFB_DATA=/path/to/mpfb2/src/mpfb/data
python tests/test_addon.py
python tools/make_characters.py
```

## Credits

The characters are built from MakeHuman's base mesh, shape targets, photographic skins, eyes, lashes and hair, all released as CC0 (public domain) by their authors; `CREDITS.md` lists them. Each person's features, colouring, beard, curls, headscarf and glasses, and all clothes and motions, are made in this project. No downloaded character pack is included.
