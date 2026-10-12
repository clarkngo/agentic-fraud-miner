#!/usr/bin/env bash
# Download the PaySim dataset into data/raw/ (requires a configured Kaggle API token).
set -euo pipefail
mkdir -p "$(dirname "$0")/raw"
kaggle datasets download -d ealaxi/paysim1 -p "$(dirname "$0")/raw" --unzip
ls -lh "$(dirname "$0")/raw"
