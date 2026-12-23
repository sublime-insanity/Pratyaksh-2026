"""Check one video: python -m server.nightcheck VIDEO --pattern 11101100010001 --width 8 --gap 1.5"""

import argparse

from . import Plan, check_video

parser = argparse.ArgumentParser(prog="python -m server.nightcheck", description="Check one torch video.")
parser.add_argument("video")
parser.add_argument("--pattern", required=True, help="14 digits, 1 for torch on and 0 for off")
parser.add_argument("--width", type=float, required=True, help="metres between the side guides")
parser.add_argument("--gap", type=float, required=True, help="widest allowed stretch with no reflector, in metres")
parser.add_argument("--picture", help="save a picture that explains the answer")
args = parser.parse_args()

try:
    result = check_video(args.video, tuple(int(c) for c in args.pattern), Plan(args.width, args.gap), args.picture)
except ValueError as error:
    parser.error(str(error))
print(f"{result.outcome.upper()}: {result.message}")
