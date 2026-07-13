#!/usr/bin/env bash
#
# Download the large model weights file PiGuard needs into ./models/.
#
# coco.names and the .pbtxt config are small text files and are committed
# directly in models/. The frozen_inference_graph.pb weights file (~13MB)
# is intentionally NOT committed to this repo - it used to be, but binary
# blobs don't belong in git history, so it's fetched on demand here.
#
# Origin: SSD MobileNet v3 (large, COCO, 2020-01-14), from the official
# TensorFlow detection model zoo:
#   http://download.tensorflow.org/models/object_detection/ssd_mobilenet_v3_large_coco_2020_01_14.tar.gz
#
# That archive's frozen_inference_graph.pb is the exact file that used to
# be committed at the root of this repository. Its checksum, computed
# before it was removed from version control, was:
#
#   sha256: 3c95e720eed1bbaf264048ab8fbe6765e5b3a64fafe64020cd53ecd14ccf2c58
#
# The matching ssd_mobilenet_v3_large_coco_2020_01_14.pbtxt (already
# committed under models/) was generated from that same archive's
# pipeline.config via OpenCV's tf_text_graph_ssd.py helper script.
#
# Usage:
#   ./scripts/download_model.sh [destination_dir]
#
set -euo pipefail

DEST_DIR="${1:-./models}"
ARCHIVE_URL="http://download.tensorflow.org/models/object_detection/ssd_mobilenet_v3_large_coco_2020_01_14.tar.gz"
EXPECTED_PB_SHA256="3c95e720eed1bbaf264048ab8fbe6765e5b3a64fafe64020cd53ecd14ccf2c58"

mkdir -p "$DEST_DIR"

if [ -f "$DEST_DIR/coco.names" ] && [ -f "$DEST_DIR/ssd_mobilenet_v3_large_coco_2020_01_14.pbtxt" ]; then
    echo "coco.names and .pbtxt already present in $DEST_DIR (committed to the repo)."
else
    echo "Warning: coco.names / .pbtxt not found in $DEST_DIR." >&2
    echo "They should already be committed under models/ in this repo." >&2
fi

WORKDIR=$(mktemp -d)
trap 'rm -rf "$WORKDIR"' EXIT

ARCHIVE_PATH="$WORKDIR/model.tar.gz"

echo "Downloading model archive from TensorFlow's model zoo ..."
if command -v wget >/dev/null 2>&1; then
    wget -q --show-progress -O "$ARCHIVE_PATH" "$ARCHIVE_URL"
elif command -v curl >/dev/null 2>&1; then
    curl -fsSL -o "$ARCHIVE_PATH" "$ARCHIVE_URL"
else
    echo "Error: need either wget or curl installed." >&2
    exit 1
fi

echo "Extracting frozen_inference_graph.pb ..."
tar -xzf "$ARCHIVE_PATH" -C "$WORKDIR"
FOUND_PB=$(find "$WORKDIR" -name frozen_inference_graph.pb -print -quit)
if [ -z "$FOUND_PB" ]; then
    echo "Error: frozen_inference_graph.pb not found inside downloaded archive." >&2
    exit 1
fi
cp "$FOUND_PB" "$DEST_DIR/frozen_inference_graph.pb"

echo "Verifying checksum of frozen_inference_graph.pb ..."
if command -v sha256sum >/dev/null 2>&1; then
    ACTUAL_SHA256=$(sha256sum "$DEST_DIR/frozen_inference_graph.pb" | awk '{print $1}')
elif command -v shasum >/dev/null 2>&1; then
    ACTUAL_SHA256=$(shasum -a 256 "$DEST_DIR/frozen_inference_graph.pb" | awk '{print $1}')
else
    echo "Warning: no sha256sum/shasum available, skipping checksum verification." >&2
    ACTUAL_SHA256=""
fi

if [ -n "$ACTUAL_SHA256" ]; then
    if [ "$ACTUAL_SHA256" != "$EXPECTED_PB_SHA256" ]; then
        echo "WARNING: checksum does not match the file originally committed to this repo." >&2
        echo "  expected: $EXPECTED_PB_SHA256" >&2
        echo "  actual:   $ACTUAL_SHA256" >&2
        echo "TensorFlow's model zoo archive contents may have changed upstream." >&2
    else
        echo "Checksum OK, matches the original file."
    fi
fi

echo "Done. Model files are in $DEST_DIR"
