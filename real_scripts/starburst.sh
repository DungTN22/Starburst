#!/bin/bash

# Change to the root of the project
cd d:/Project/Starbust/starburst

# (Re)Deploy Chakra, the scheduler plugin.
kubectl delete deployment chakra-scheduler

kubectl apply -f chakra/chakra_admin.yaml

kubectl apply -f chakra/chakra.yaml

cd starburst/sweep

python submit_sweep.py --config ../sweep_examples/artifact_eval/starburst.yaml