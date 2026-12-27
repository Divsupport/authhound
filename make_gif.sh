# make_gif.sh - turn the newest screen recording on the Desktop into docs/demo.gif
set -e                                  # stop if something goes wrong
cd "$(dirname "$0")"
MOVIE="${1:-$(ls -t "$HOME"/Desktop/*.mov 2>/dev/null | head -1)}"
if [ -z "$MOVIE" ]; then
  echo "I found no .mov file on your Desktop. Record first, then run me again."
  exit 1
fi
echo "Using: $MOVIE"
mkdir -p docs
# 8 pictures a second and 960 wide: sharp enough to read, small enough for GitHub
ffmpeg -v error -y -i "$MOVIE" -filter_complex \
  "fps=8,scale=960:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle" \
  docs/demo.gif
echo "Saved docs/demo.gif, $(du -h docs/demo.gif | cut -f1 | tr -d ' ')"
if [ "$(stat -f %z docs/demo.gif)" -gt 10000000 ]; then
  echo "That is big for a web page. Record a shorter video, about 30 seconds."
fi
