# Change to the root of the project
Set-Location "D:\Project\Starbust\starburst"

# (Re)Deploy Chakra, the scheduler plugin.
# Ignore error if deployment doesn't exist yet
kubectl delete deployment chakra-scheduler --ignore-not-found=true

kubectl apply -f chakra\chakra_admin.yaml
kubectl apply -f chakra\chakra.yaml

Set-Location "starburst\sweep"

python submit_sweep.py --config ..\sweep_examples\artifact_eval\starburst.yaml
