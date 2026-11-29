# 5. Keyless deploys; Terraform applied by the owner

**Status:** accepted

**Context.** v1 stored a service-account JSON key in GitHub secrets.

**Decision.** GitHub Actions authenticates with Workload Identity Federation, limited to
`main` of this repository, as a deployer that can only push images and update three Cloud
Run resources. Terraform (APIs, datasets, identities, jobs, services, secrets) is applied by
the owner from Cloud Shell via `infra/bootstrap.sh`.

**Why.** No long-lived keys exist anywhere. The CI identity never needs IAM-admin rights.

**Consequences.** Infrastructure changes need one manual command; application changes deploy
automatically on merge.
