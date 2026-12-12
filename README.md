# SkinSight
**كلية الهندسة - جامعة قناة السويس**
Faculty of Engineering, Suez Canal University
Electrical Engineering Department

---

# SkinSight: Project Documentation

A university project: a website that sends a photo of a skin spot to an AI model and shows its prediction. The app is packaged with Docker and deployed to AWS automatically.

> **Disclaimer.** SkinSight is a student project and a technical demo. It does not give a medical diagnosis and must not be used to make health decisions. Anyone worried about a skin spot should see a doctor.

## Contents

- [Running the project locally](#running-the-project-locally)
- [Overview](#overview)
- [What the app does](#what-the-app-does)
- [Application architecture](#application-architecture)
- [The model](#the-model)
- [Docker images](#docker-images)
- [AWS infrastructure](#aws-infrastructure)
- [Security](#security)
- [Server setup (Ansible)](#server-setup-ansible)
- [CI/CD (GitHub Actions)](#cicd-github-actions)
- [Demo guide](#demo-guide)

---

## Running the project locally

This section shows how to install and run SkinSight on your own laptop with Docker. The same two containers run on AWS, so nothing here needs an AWS account.

![Local setup in short](images/image1.png)

*Local setup in short*

### What you need

| Tool | Why |
| --- | --- |
| Git | To download the repository |
| Docker (Docker Desktop on Windows or macOS) | To build and run the backend and frontend containers |
| Internet connection | The backend build downloads the model file (about 248 MB) from the GitHub Release |
| Free disk space | A few GB for the images |

### Get the code

```bash
git clone https://github.com/Eng-Moaz/SkinSight
cd skinsight
```

### Build and run with Docker

The two containers must be able to reach each other, so they share one Docker network. The frontend finds the backend through the `BACKEND_URL` setting.

![What runs on your laptop](images/image2.png)

*What runs on your laptop*

```bash
# one network for both containers
docker network create skinsight-net

# build the two images (the first backend build downloads the model)
docker build -t skinsight-backend ./backend
docker build -t skinsight-frontend ./frontend

# start the backend, then the frontend
docker run -d --name backend --network skinsight-net -p 8000:8000 skinsight-backend
docker run -d --name frontend --network skinsight-net -p 8080:8080 \
  -e BACKEND_URL=http://backend:8000 skinsight-frontend
```

Wait a few seconds after the backend starts, because it loads the model first.

### Check that it works

| Check | Expected result |
| --- | --- |
| http://localhost:8000/health | The backend answers |
| http://localhost:8080/api/health | The frontend forwards the request to the backend and it answers |
| http://localhost:8080 | The SkinSight page opens in the browser |

Upload a photo and press **Analyze image** to see the prediction. The **Download samples** button on the upload page needs the S3 bucket from the AWS deployment. Without it, use any JPG, PNG or WebP photo, or the files in `infra/samples/skinsight-samples/`.

### Stop and clean up

```bash
docker rm -f frontend backend
docker network rm skinsight-net
```

### Common problems

- **Port already in use:** close the program using port 8000 or 8080, or change the left number in the `-p` option.
- **Frontend shows an error after upload:** check that the backend container is running (`docker ps`) and that `BACKEND_URL` points to it.
- **Build is slow the first time:** the model download is large; later builds reuse the cache.

---

## Overview

A user uploads a photo of a skin lesion. The backend checks the file, runs it through an ensemble of three neural networks, and returns a score for each of seven lesion types, the top type, a risk label and an uncertainty flag.

### Project goals

SkinSight has five goals, and each one is met with a specific tool.

- **Serve a model behind a simple UI:** React builds the page the user sees, and FastAPI runs the model behind it.
- **Package every part:** Docker images for the frontend and the backend, so they run the same way on any machine.
- **Build AWS from code:** Terraform creates the AWS resources from files instead of manual clicks.
- **Configure servers automatically:** Ansible sets up the servers the same way every time.
- **Ship without stored AWS keys:** GitHub Actions logs in to AWS with a role, so no keys are saved in the repository.

![The tool used for each goal](images/image4.png)

*The tool used for each goal*

### Technology stack

- **Frontend:** React, served by Nginx
- **Backend:** Python 3.12, FastAPI, ONNX Runtime
- **Model:** EfficientNet-B4, ConvNeXt-Tiny, DenseNet201, trained on HAM10000
- **Containers:** Docker, GitHub Container Registry (GHCR)
- **Infrastructure:** AWS (us-east-1), Terraform
- **Storage:** Amazon S3 (a bucket with the sample photos)
- **Configuration:** Ansible
- **CI/CD:** GitHub Actions
- **Code quality:** Ruff, ESLint, SonarCloud

---

## What the app does

![User flow](images/image6.png)

*User flow*

### Lesion types and risk labels

| High risk | Low risk |
| --- | --- |
| Melanoma | Melanocytic nevus (mole) |
| Basal cell carcinoma | Benign keratosis |
| Actinic keratosis | Dermatofibroma |
| | Vascular lesion |

> **Important.** The risk label looks only at the top type. A "low risk" result can still give melanoma a noticeable score, so low risk does not mean safe.

### Sample photos

The upload page has a **Download samples** button. It downloads `skinsight-samples.zip`, a folder with one photo for each of the 7 types. Each file is named after its correct type (for example `Melanoma.jpg`), so a tester can upload it and compare the model's answer with the file name. A `SOURCES.txt` file in the folder lists where the photos come from.

- **Where the file lives:** an Amazon S3 bucket named `skinsight-samples-<account id>`. The button links straight to it, so the download does not go through our servers.
- **Who can download it:** anyone with the link, but only that one file. The bucket cannot be listed.
- **Where the photos come from:** the ISIC 2018 Task 3 test set (ISIC Archive, CC BY-NC). The model was not trained on this test set.
- **How they were chosen:** we kept photos that the model predicts correctly, so this is a demonstration set and not a measure of accuracy. In a first check of 49 photos from the same test set, the model got 33 right. The mole sample scores just under 50%, so the website adds its "not very sure" note for it.
- **How to change them:** replace the files in `infra/samples/skinsight-samples/` and run Apply. Terraform zips the folder and uploads it.

---

## Application architecture

The browser only talks to the frontend. The frontend forwards anything under `/api` to the backend, so the browser sees one public address and the backend can stay private.

![Frontend and backend containers](images/image8.png)

*Frontend and backend containers*

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/health` | GET | Health check |
| `/predict` | POST | Upload an image, get a prediction |

The `/predict` endpoint returns JSON with `top_type`, `confidence`, `risk`, `uncertain` and all 7 scores.

---

## The model

![Prediction pipeline: three networks, four versions of the photo](images/image10.png)

*Prediction pipeline: three networks, four versions of the photo*

Trained on HAM10000 and exported as one ONNX file (about 248 MB) that runs with ONNX Runtime only. In plain words: three reviewers look at four versions of the photo, and their answers are averaged.

---

## Docker images

An image is the package; a container is that package running. Images are stored in GHCR (GitHub Container Registry).

- **Backend image:** `python:3.12-slim`, install the Python packages, download the model, copy the app code. Runs as non-root on port 8000.
- **Frontend image (multi-stage):** Node builds the React app, then non-root Nginx serves only the built files on port 8080. `BACKEND_URL` tells Nginx where the backend is.

---

## AWS infrastructure

Everything runs in region `us-east-1`.

```mermaid
flowchart TD
    U["Users<br/>browser"] --> CF["CloudFront<br/>public HTTPS address"]
    CF --> IGW["Internet gateway<br/>HTTP, port 80"]

    S3["S3 bucket<br/>sample photos (zip)"]
    U -. "Download samples" .-> S3

    subgraph VPC["VPC · 10.0.0.0/16"]
        subgraph PUB["Public subnet · 10.0.1.0/24<br/>Has a route to the internet gateway"]
            FE["Frontend server<br/>Nginx + React · t3.micro<br/>Elastic IP"]
            NAT["NAT gateway<br/>lets the backend call out<br/>Elastic IP"]
        end
        subgraph PRIV["Private subnet · 10.0.2.0/24<br/>The internet cannot start a connection to it.<br/>It can only call out through the NAT gateway."]
            BE["Backend server<br/>FastAPI + model · t3.small<br/>no public IP"]
        end
    end

    IGW --> FE
    FE -- "API calls, port 8000<br/>(the API is not public)" --> BE
    BE -- "image pull leaves through NAT" --> NAT
    GHCR["GHCR · Docker images"]
    GHCR -. "frontend pulls through the internet gateway (no NAT)" .-> FE
    NAT -. "backend pulls through the NAT gateway" .-> GHCR
```

*AWS architecture*

Infrastructure as code: the whole infrastructure is created with Terraform.

---

## Security

*Who can reach which server*

| Entry point | Who gets in | Why |
| --- | --- | --- |
| Frontend, port 80 | Anyone | Visitors and CloudFront |
| Frontend, SSH 22 | Only the GitHub runner, while deploying | Temporary rule for Ansible |
| Backend, API 8000 | Only the frontend server | The API is not public |
| Backend, SSH 22 | Only through the frontend | The frontend is the jump host |
| S3 bucket, samples zip | Anyone with the link | Only this one file can be downloaded. The bucket cannot be listed or changed from outside |

### No stored AWS credentials

- **AWS credentials:** none are stored. GitHub logs in with a role that trusts this repository's main branch.
- **Secrets:** only `AWS_ROLE_ARN` and `SSH_PRIVATE_KEY`, kept in GitHub and not in code.
- **Containers:** both run as non-root.
- **Demo note:** CloudFront to the frontend uses plain HTTP, so use sample photos only.
- **Public bucket:** the S3 bucket only holds public sample photos taken from a public dataset. Never put anything private in it.

---

## Server setup (Ansible)

Terraform builds empty servers and Ansible configures them.

![How Ansible reaches the servers](images/image19.png)

*How Ansible reaches the servers*

- **Machines:** two EC2 servers, the frontend in the public subnet and the backend in the private subnet.
- **Inventory:** Terraform writes both server IPs into the Ansible inventory automatically.
- **Access:** the GitHub runner connects by SSH to the frontend, which is the jump host to reach the backend.
- **Configuration:** install Docker on both servers, then start the backend container and the frontend container.
- **Images:** both servers pull their image from GHCR, the frontend through the internet gateway and the backend through the NAT gateway.

---

## CI/CD (GitHub Actions)

A push to `main` starts CI and CD side by side. CD does not wait for CI.

```mermaid
flowchart LR
    P["git push<br/>to main"] --> CI["CI · check the code<br/>(also on pull requests)<br/>lint-backend: Ruff<br/>lint-frontend: ESLint"]
    P --> B["CD · build<br/>both images, in parallel"]
    B --> G["GHCR<br/>push as latest"]
    G --> D["deploy<br/>calls Apply only if<br/>AUTO_DEPLOY is true"]
```

*CI and CD after a push to main*

> Backend tests exist and use a fake model, but CI does not run them yet.

### The Apply workflow

One run creates the infrastructure and deploys the app.

1. Log in to AWS with the role
2. Run Terraform apply
3. Write the server IPs into the Ansible inventory
4. Install Ansible on the runner
5. Open SSH for the runner IP only
6. Run the playbook to start both containers
7. Close SSH, which also runs if the deploy fails

SSH from the internet is closed except while the playbook runs. The run summary ends with the app's CloudFront address. If a run is cancelled, check that the SSH rule was removed.

### The Destroy workflow

This workflow removes everything that Apply created. The S3 state bucket stays.

---

## Demo guide

![Demo steps](images/image24.png)

*Demo steps*

Have sample photos ready: press **Download samples** on the upload page, unzip the folder and upload the photos one by one. Say clearly that this is a student demo and not a medical tool.
