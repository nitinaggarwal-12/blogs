# Part 2: Terraform Blueprint - Pattern B (Dedicated Silos & Air-Gapped GKE)

Provisions a dedicated **Zero-Trust Tenant Silo** on Google Cloud:
* Separated **Cloud HSM FIPS 140-3 Level 3 CMEK** crypto keys: `${var.tenant_id}-silo-cmek` (tenant data-plane & runtime kill-switch) and `${var.tenant_id}-gke-etcd-cmek` (GKE control-plane etcd encryption, isolated from kill-switch drills).
* **VPC Service Controls (VPC-SC)** service perimeter (`perimeter_<tenant>_sovereign`) locking down 21 Google Cloud APIs (Gemini / AI Platform, Discovery Engine, Model Armor, DLP, AlloyDB, Cloud SQL, Spanner, Firestore, Memorystore, BigQuery, Cloud Storage, Filestore, Artifact Registry, Cloud KMS, GKE, Cloud Run, Secret Manager, Logging, STS, and IAM Credentials) with optional CI/CD access levels and regional Model Armor REP ingress.
* Isolated Silo VPC with `0.0.0.0/0` internet egress deny, `restricted.googleapis.com` (`199.36.153.4/30`) private Cloud DNS routing, regional PSC endpoint reservation for `modelarmor.<region>.rep.googleapis.com`, and a **Standard Private GKE Cluster** (`n2d` `AMD SEV-SNP` Confidential CPU pool + optional `a3-highgpu-1g` `Intel TDX` / `NVIDIA H100 80GB` Confidential GPU pool for local **Gemma 3 27B IT** serving).
* Opt-in **IAM Principal Access Boundary (PAB)** allowlist policy and **Cloud Access Approval** enrollment.
* Dedicated single-tenant issuer-locked **Workload Identity Federation (WIF)** pool (`0` peer tenants), deterministic `sha256` 2LO workload SA bound to the Cloud HSM CMEK kill-switch, and per-agent **Memory Bank in Gemini** `roles/aiplatform.memoryUser` IAM `memoryScope` **CEL** conditions (`wif_and_memory_cel.tf`).

## Quickstart (1-Click Automated Script or Manual CLI)

```bash
# Option 1: 1-Click Automated Validation + 6-Check Policy & 10-SaaS Verification
./deploy_1click.sh --apply

# Option 2: Step-by-Step Terraform CLI
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform plan
terraform apply

# Verify all 6 Pattern B Policy & Revocation State-Machine Checks + 10 Third-Party SaaS Connectors
python3 -B ../../pattern-b-sovereign-silo/exfiltration-and-cmek-revocation-tests/run_silo_security_tests.py
python3 -B ../../scripts/verify_5_third_party_saas_products.py --pattern pattern-b --verbose
```

## Bidirectional 10 Non-Google Third-Party SaaS & CMEK Kill-Switch Verification
* **Manual Playbook**: [`docs/10-THIRD-PARTY-SAAS-3-PATTERN-MANUAL-TESTING-PLAYBOOK.md`](../../docs/10-THIRD-PARTY-SAAS-3-PATTERN-MANUAL-TESTING-PLAYBOOK.md)
* **Live Third-Party SaaS Target Consoles (Side B • `HTTP 423 Locked` CMEK Kill-Switch)**: `https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/thoughtspot-spotter?format=json (and https://t2zbugodcr2m7aimjudycgm65q0wopps.lambda-url.us-east-1.on.aws/saas-ui/<target>?format=json)`
