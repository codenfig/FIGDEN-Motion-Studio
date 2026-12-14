# Prerequisites and installation

Made by Michael Baltazar Chambi

- Blender 4.5 LTS with bundled Python; earlier tests used 4.5.16 Intel macOS. Blender 5.x is unverified and does not support Intel Macs.
- Intel Mac: macOS 11.2+, compatible Metal 2.2 GPU. See https://www.blender.org/download/requirements/ . 8 GB RAM practical minimum, 16–32 GB recommended.
- Compatible humanoid rig; optional MPFB (https://github.com/makehumancommunity/mpfb2).
- Optional Rhubarb executable (https://github.com/DanielSWolf/rhubarb-lip-sync/releases), licensed FBX/BVH assets, 16-bit PCM WAV for analysis. MP3 soundtrack with manual BPM is supported.
- No external pip packages required for core operation. Git, ZIP and Python 3 are developer packaging tools.

Download branch archive, extract, ZIP the figden_motion_studio folder itself, then Blender Preferences > Add-ons > Install from Disk. Enable FIGDEN, open 3D View sidebar (N). Verify `import figden_motion_studio as f; print(f.bl_info)` in Blender console. Close Blender before updating; back up projects and old add-on.

```sh
git clone -b feature/phase2-rigging https://github.com/codenfig/FIGDEN-Motion-Studio.git
cd FIGDEN-Motion-Studio
python3 -m compileall -q figden_motion_studio
zip -r FIGDEN-Motion-Studio.zip figden_motion_studio -x '*/__pycache__/*' '*.pyc'
```
Intel Mac user add-on folder: `~/Library/Application Support/Blender/4.5/scripts/addons`.
