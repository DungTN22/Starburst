#!/bin/bash

# Get the project root directory (parent of real_scripts)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$SCRIPT_DIR"

# (Re)Deploy Chakra, the scheduler plugin.
kubectl delete deployment chakra-scheduler --ignore-not-found=true

kubectl apply -f chakra/chakra_admin.yaml
kubectl apply -f chakra/chakra.yaml

cd starburst/sweep

python3 submit_sweep.py --config ../sweep_examples/artifact_eval/starburst.yaml