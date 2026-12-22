"""Minimal render runner: builds the scene and renders a frame range."""
import argparse
import os
import subprocess
import sys

ap = argparse.ArgumentParser()
ap.add_argument("--blender", default="blender")
ap.add_argument("--start", type=int, default=1)
ap.add_argument("--end", type=int, default=1080)
ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--out", default="frames")
ap.add_argument("--res", type=int, default=720)
args = ap.parse_args()

root = os.path.dirname(os.path.abspath(__file__))
cmd = [args.blender, "-b", "--python", os.path.join(root, "scene", "main.py"),
       "--", "--start", str(args.start), "--end", str(args.end),
       "--samples", str(args.samples), "--res", str(args.res), "--out", os.path.join(root, args.out)]
print("+", " ".join(cmd), flush=True)
sys.exit(subprocess.call(cmd))
