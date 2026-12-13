<div align="center">

# SkinSight

**Upload a photo of a skin spot and get an AI prediction across seven lesion types.**

Faculty of Engineering, Suez Canal University · Electrical Engineering Department

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![ONNX](https://img.shields.io/badge/ONNX_Runtime-005CED?logo=onnx&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![Terraform](https://img.shields.io/badge/Terraform-7B42BC?logo=terraform&logoColor=white)
![Ansible](https://img.shields.io/badge/Ansible-EE0000?logo=ansible&logoColor=white)
![AWS](https://img.shields.io/badge/AWS-232F3E?logo=amazonwebservices&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-2088FF?logo=githubactions&logoColor=white)

</div>

> **Disclaimer.** SkinSight is a student project and a technical demo. It does not give a medical diagnosis and must not be used to make health decisions. Anyone worried about a skin spot should see a doctor.

## Contents

- [Overview](#overview)
- [Quick start](#quick-start)
- [How it works](#how-it-works)
- [Skin check](#skin-check)
- [The model](#the-model)
- [Sample photos](#sample-photos)
- [Repository layout](#repository-layout)
- [Docker images](#docker-images)
- [AWS infrastructure](#aws-infrastructure)
- [Monitoring](#monitoring)
- [Security](#security)
- [CI/CD](#cicd)
- [Demo guide](#demo-guide)
- [Known limitations](#known-limitations)

## Overview

A user uploads a photo. The backend checks the file and asks a small multimodal model whether it really shows skin. Photos that pass are run through an ensemble of three neural networks and returns a score for each of seven lesion types, the top type, a risk label and an uncertainty flag. The whole system is packaged with Docker, built on AWS with Terraform, configured with Ansible and shipped by GitHub Actions without any stored AWS keys.

| Area | Technology |
| --- | --- |
| Frontend | React (Vite), served by Nginx |
| Backend | Python 3.12, FastAPI, ONNX Runtime |
| Skin check | Gemini Flash Lite through KodeKloud's KodeKey (OpenAI-compatible API) |
| Model | EfficientNet-B4, ConvNeXt-Tiny, DenseNet201, trained on HAM10000 |
| Containers | Docker, GitHub Container Registry (GHCR) |
| Infrastructure | AWS (us-east-1): VPC, EC2, NAT gateway, CloudFront, S3 |
| Monitoring | Route 53 health check, CloudWatch alarm and dashboard, SNS email |
| Provisioning | Terraform (modules) and Ansible |
| CI/CD | GitHub Actions |
| Code quality | Ruff, ESLint, SonarCloud |

## Quick start

You need Git and Docker. The first backend build downloads the model (about 248 MB) from the GitHub Release.

```bash
git clone https://github.com/Eng-Moaz/SkinSight
cd SkinSight

docker network create skinsight-net

docker build -t skinsight-backend ./prediction-service
docker build -t skinsight-frontend ./frontend

docker run -d --name backend --network skinsight-net -p 8000:8000 skinsight-backend
docker run -d --name frontend --network skinsight-net -p 8080:8080 \
  -e BACKEND_URL=http://backend:8000 skinsight-frontend
```

Wait a few seconds for the backend to load the model, then check:

| Address | Expected |
| --- | --- |
| http://localhost:8000/health | The backend answers |
| http://localhost:8080/api/health | The frontend forwards the request to the backend |
| http://localhost:8080 | The SkinSight website |

To stop and clean up:

```bash
docker rm -f frontend backend
docker network rm skinsight-net
```

**Troubleshooting**

- *Port already in use:* close the program using port 8000 or 8080, or change the left number of `-p`.
- *Error after uploading:* check that the backend container is running (`docker ps`) and that `BACKEND_URL` points to it.
- *Slow first build:* the model download is large. Later builds use the cache.

**Skin check locally:** it is off unless you pass a key to the backend (`-e KODEKEY_API_KEY=...`). Without it every photo is classified.

**Without Docker** (development): see [prediction-service/README.md](prediction-service/README.md) and [frontend/README.md](frontend/README.md). The frontend uses fake results by default in development, so set `VITE_USE_MOCK=false` in `frontend/.env.local` to talk to a real backend.

## How it works

The browser only talks to the frontend. Nginx forwards everything under `/api` to the backend, so users see one public address and the backend stays private.

```mermaid
flowchart LR
    B["Browser"] --> N["Frontend<br/>Nginx + React"]
    N -- "/api/*" --> A["Backend<br/>FastAPI + ONNX Runtime"]
    A -- "1. is this skin?" --> K["KodeKey<br/>multimodal model"]
    A -- "2. classify" --> M[("Model<br/>3 networks, one .onnx file")]
```

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/health` | GET | Health check |
| `/predict` | POST | Upload an image (form field `file`), get a prediction |

`/predict` returns JSON with `top_type`, `confidence`, `risk`, `uncertain` and the scores of all 7 types. It accepts JPEG, PNG and WebP up to 10 MB. A photo that does not show skin gets status 422 and the message "This does not look like a photo of skin".

### Risk labels

| High risk | Low risk |
| --- | --- |
| Melanoma | Melanocytic nevus (mole) |
| Basal cell carcinoma | Benign keratosis |
| Actinic keratosis | Dermatofibroma |
| | Vascular lesion |

The label looks only at the top type. A low risk result can still give melanoma a noticeable score, so low risk does not mean safe. When the top score is below 50% the result is flagged as uncertain.

## Skin check

Before the classifier runs, a small multimodal model (Gemini Flash Lite through KodeKloud's KodeKey, an OpenAI-compatible API) answers one question: is this a photo of skin? If not, `/predict` answers 422 and the website asks for a photo of a skin spot. If the key is missing or the call fails, the check is skipped so a demo never breaks. Photos are sent to that service only for this check.

## The model

Three networks are trained on the HAM10000 dataset and exported into a single ONNX file that runs with ONNX Runtime only, with no PyTorch needed at runtime. For each photo the service makes four flipped versions (test-time augmentation), runs all three networks on each and averages the answers. In plain words: three reviewers look at four versions of the photo and their answers are averaged.

The model file is not stored in Git. It is published as `skin_lesion_ensemble.onnx` in the repository's GitHub Releases, and the backend Dockerfile downloads it during the build. The training notebook is in `model/notebooks/`.

## Sample photos

The upload page has a **Download samples** button for people who have no photo at hand, for example when presenting to a doctor. It downloads `skinsight-samples.zip`, a folder with one photo per lesion type plus four ordinary photos for the skin check. Each file is named after its correct type (for example `Melanoma.jpg`), so a tester uploads it and compares the model's answer with the file name.

- **Hosting:** an Amazon S3 bucket named `skinsight-samples-<account id>`, created once by hand with `samples/upload.sh`. It is not part of Terraform, so Destroy does not delete it. The button links straight to it, so the download does not use our servers.
- **Access:** anyone with the link can download that one file. The bucket cannot be listed.
- **Source:** the ISIC 2018 Task 3 test set (ISIC Archive, CC BY-NC), which the model was not trained on. Credits are in `SOURCES.txt` inside the folder.
- **Non-skin photos:** four ordinary photos named `Not skin - ...` (a lake, a cat, a car, a pizza, from Wikimedia Commons). Upload them to show the skin check: the website refuses them instead of predicting.
- **Selection:** we kept photos that the model predicts correctly, so this is a demonstration set and not a measure of accuracy. In a first check of 49 photos from the same test set, the model got 33 right. The mole sample scores just under 50%, so the website shows its "not very sure" note for it.
- **Changing them:** replace the files in `samples/skinsight-samples/` and run `samples/upload.sh`.
- **Local runs:** the button needs the deployed bucket. Locally, use the files in `samples/skinsight-samples/` directly.

## Repository layout

```
.
├── frontend/             React app, Dockerfile, Nginx template
├── prediction-service/   FastAPI app, Dockerfile, tests
├── model/                Training notebook and ONNX export requirements
├── infra/
│   ├── envs/dev/         Terraform entry point (wires the modules together)
│   ├── modules/          vpc, subnet, nat, security, ec2, cloudfront, monitoring
│   ├── ansible/          Inventory settings and the playbook
├── samples/              Sample photos and upload.sh (uploads the zip to S3)
├── docs/presentation/    Animated project walkthrough (open the HTML file)
└── .github/workflows/    ci.yml, cd.yml, apply.yml, destroy.yml
```

## Docker images

An image is the package and a container is that package running. Both images are public in GHCR.

| Image | Contents |
| --- | --- |
| `ghcr.io/eng-moaz/skinsight/prediction-service` | `python:3.12-slim`, Python packages, the downloaded model and the app code. Runs as non-root on port 8000. |
| `ghcr.io/eng-moaz/skinsight/frontend` | Multi-stage build: Node builds the React app, then non-root Nginx serves the built files on port 8080. `BACKEND_URL` tells Nginx where the backend is. |

The backend uses `python:3.12-slim` and not Alpine because ONNX Runtime has no wheels for Alpine's musl libc.

## AWS infrastructure

Everything runs in `us-east-1` and is created by Terraform from small modules. Ansible then installs Docker and starts the containers. More detail is in [infra/README.md](infra/README.md).

```mermaid
flowchart TD
    U["Users<br/>browser"] --> CF["CloudFront<br/>public HTTPS address"]
    CF --> IGW["Internet gateway<br/>HTTP, port 80"]

    S3["S3 bucket<br/>sample photos (zip)"]
    U -. "Download samples" .-> S3
    KK["KodeKey API<br/>skin check"]

    subgraph VPC["VPC · 10.0.0.0/16"]
        subgraph PUB["Public subnet · 10.0.1.0/24"]
            FE["Frontend server<br/>Nginx + React · t3.micro<br/>Elastic IP"]
            NAT["NAT gateway<br/>Elastic IP"]
        end
        subgraph PRIV["Private subnet · 10.0.2.0/24"]
            BE["Backend server<br/>FastAPI + model · t3.small<br/>no public IP"]
        end
    end

    IGW --> FE
    FE -- "API calls, port 8000" --> BE
    NAT -. "skin check call" .-> KK
    BE -- "outbound only" --> NAT
    GHCR["GHCR · Docker images"]
    GHCR -. "frontend pulls through the internet gateway" .-> FE
    NAT -. "backend pulls through the NAT gateway" .-> GHCR
```

- **Public subnet:** has a route to the internet gateway. It holds the frontend and the NAT gateway.
- **Private subnet:** the internet cannot start a connection to it. The backend reaches the internet only through the NAT gateway, to pull its image.
- **Ansible access:** the GitHub runner connects by SSH to the frontend, which acts as the jump host to reach the backend. Terraform writes both IPs into the inventory.
- **Monitoring:** see [Monitoring](#monitoring).
- **Cost:** while running, about $0.09 per hour. The NAT gateway is the largest part. Run Destroy when you are not demoing.

## Monitoring

```mermaid
flowchart LR
    R["Route 53<br/>health check<br/>every 30 s"] -- "GET /api/health" --> CF["CloudFront<br/>then frontend, then backend"]
    R --> A["CloudWatch alarm<br/>skinsight-unhealthy"]
    A --> E["SNS<br/>email"]
    A --> D["CloudWatch dashboard<br/>skinsight"]
```

- **Health check:** Route 53 calls `/api/health` through CloudFront every 30 seconds. The request passes the frontend and the backend, so it tests the whole chain.
- **Alarm:** after three failed checks `skinsight-unhealthy` goes to ALARM and emails the address in the `ALERT_EMAIL` repository variable. It emails again on recovery. No data from the health check also counts as a failure.
- **Dashboard:** a CloudWatch dashboard named `skinsight` shows the alarm, the health check, website requests, 4xx and 5xx error rates, server CPU and server status checks. The Apply run summary ends with its link. Memory is not shown because it needs an agent on the servers.
- **Setup:** set the `ALERT_EMAIL` variable, run Apply, then click the confirmation link in the email AWS sends. Until it is clicked no alerts arrive.
- **Cost:** about $0.50 per month for the health check and $0.10 for the alarm. The dashboard is free. Destroy deletes all of them.

### Trigger the alarm by hand (for demos)

Run this in a terminal where the AWS CLI is logged in. It forces the alarm into the ALARM state and sends the alert email without breaking anything:

```bash
aws cloudwatch set-alarm-state --alarm-name skinsight-unhealthy --state-value ALARM --state-reason "test" --region us-east-1
```

The alarm turns red on the dashboard within seconds. About a minute later it returns to OK on its own, because the app is really healthy, and sends the recovery email. To return it to OK right away:

```bash
aws cloudwatch set-alarm-state --alarm-name skinsight-unhealthy --state-value OK --state-reason "demo over" --region us-east-1
```

To test the real health check instead, stop the `skinsight-backend` instance in the EC2 console, wait 3 to 5 minutes for the alert, then start it again. The site shows an error on upload while it is stopped.

## Security

| Entry point | Who can reach it | Why |
| --- | --- | --- |
| Frontend, port 80 | Anyone | Visitors and CloudFront |
| Frontend, SSH 22 | Only the GitHub runner, only while deploying | Temporary rule for Ansible |
| Backend, port 8000 | Only the frontend server | The API is not public |
| Backend, SSH 22 | Only the frontend server | The frontend is the jump host |
| S3 bucket | Anyone, for one file | Only the samples zip can be downloaded |

- **No stored AWS keys:** GitHub logs in to AWS with a role through OIDC. The role trusts only this repository's `main` branch.
- **Secrets:** only `AWS_ROLE_ARN`, `SSH_PRIVATE_KEY` and `KODEKEY_API_KEY`, kept in GitHub and never in code.
- **Containers:** both run as non-root.
- **Photos leave our servers:** each upload is sent once to KodeKey for the skin check. Use sample or non-identifying photos only. If the key is missing or the call fails, the check is skipped and nothing is sent.
- **Public bucket:** it holds only public sample photos from a public dataset. Never put anything private in it.
- **Plain HTTP inside:** CloudFront talks HTTP to the frontend, so use sample photos only in demos.

## CI/CD

A push to `main` starts CI and CD side by side. CD does not wait for CI.

```mermaid
flowchart LR
    P["git push<br/>to main"] --> CI["CI<br/>lint-backend: Ruff<br/>lint-frontend: ESLint"]
    P --> B["CD · build<br/>both images, in parallel"]
    B --> G["GHCR<br/>push as latest"]
    G --> D["deploy<br/>calls Apply only if<br/>AUTO_DEPLOY is true"]
```

| Workflow | Trigger | What it does |
| --- | --- | --- |
| `ci.yml` | Pull requests and pushes to `main` | Lints the backend (Ruff) and the frontend (ESLint) |
| `cd.yml` | Push to `main` or manual | Builds both images, pushes them to GHCR, then calls Apply if the repository variable `AUTO_DEPLOY` is `true` |
| `apply.yml` | Manual or called by CD | Creates the infrastructure and deploys the app |
| `destroy.yml` | Manual only | Deletes everything Apply created. The Terraform state bucket stays |

**What Apply does**

1. Log in to AWS with the role.
2. Run `terraform apply`.
3. Write the server IPs into the Ansible inventory.
4. Open SSH for the runner's IP only.
5. Run the playbook, which starts both containers.
6. Close SSH. This step also runs if the deploy fails.

The run summary ends with the app's CloudFront address. If a run is cancelled, check that the SSH rule was removed.

**Setup (once)**

- Repository secrets: `AWS_ROLE_ARN`, `SSH_PRIVATE_KEY` and `KODEKEY_API_KEY` (optional, enables the skin check).
- Repository variable: `AUTO_DEPLOY` set to `true` to deploy after every push, or `false` to deploy manually.
- Repository variable `ALERT_EMAIL` (optional): the address for health alerts. AWS sends one confirmation email after the first Apply, and the link in it must be clicked.
- The AWS role needs permissions for EC2, VPC, CloudFront, CloudWatch alarms and dashboards, Route 53 health checks, SNS and the state bucket. The sample bucket is created by hand, so the role needs no S3 access to it.

## Demo guide

1. Run Apply (or open the already deployed CloudFront address).
2. Open the website and go to the upload page.
3. Press **Download samples**, unzip the folder and upload the lesion photos one by one. Compare each result with the file name.
4. Upload the `Not skin` photos to show that the website refuses photos that are not skin.
5. Open the CloudWatch dashboard `skinsight`, run the [alarm command](#trigger-the-alarm-by-hand-for-demos), and show the alarm turning red and the email arriving.
6. Say clearly that this is a student demo and not a medical tool.
7. Run Destroy afterwards to stop the cost.

## Known limitations

- The prediction is a demo and was not clinically validated.
- The skin check is a model too. It can wrongly accept a photo of a face or hand, or wrongly refuse a blurry skin photo.
- If KodeKey is unreachable or out of tokens, uploads go through without the check.
- CloudFront to the frontend uses plain HTTP.
- CI only lints. The backend tests exist and use a fake model, but CI does not run them yet.
- CD does not wait for CI to pass.
