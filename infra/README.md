# Infrastructure

```
Users -> CloudFront -> frontend server (public subnet) -> backend server (private subnet)
Users -> S3 bucket (sample photos, "Download samples" button)
```

## Layout

```
envs/dev/    main.tf connects the modules, backend.tf stores the state in S3
modules/     vpc, subnet, nat, security, ec2, cloudfront, s3
samples/     the sample photos that Terraform zips and uploads to S3
ansible/     playbook.yml installs Docker and runs both containers
```

## Workflows

| Workflow | When it runs | What it does |
|---|---|---|
| CD | push to `main` | builds and pushes both images, then calls Apply if `AUTO_DEPLOY` is `true` |
| Apply | called by CD, or by hand | Terraform creates the servers, Ansible deploys the containers |
| Destroy | by hand only | deletes everything |

Terraform writes the server IPs into the Ansible inventory, so nothing is copied by hand.
SSH is opened for the GitHub runner only while Ansible runs.

## Setup (once)

In the repository, open Settings, then Secrets and variables, then Actions.

| Type | Name | Value |
|---|---|---|
| Secret | `AWS_ROLE_ARN` | ARN of the AWS role GitHub logs in with |
| Secret | `SSH_PRIVATE_KEY` | full contents of the `depi-tasks` private key file |
| Variable | `AUTO_DEPLOY` | `true` to deploy on every push to `main` |

The AWS role must trust this repository and have EC2, CloudFront, SSM parameter and state bucket access.
It also needs S3 access to buckets named `skinsight-samples-*`, or Apply fails when it creates the sample bucket.

## Sample photos

The website's **Download samples** button links to `skinsight-samples.zip` in an S3 bucket named `skinsight-samples-<account id>`.
The s3 module zips `samples/skinsight-samples/` and uploads it. A bucket policy lets anyone download that one file. Nothing else can be read.
To change the photos, replace the files in `samples/skinsight-samples/` and run Apply.
The link in `frontend/src/config.js` must match the bucket name. Destroy deletes the bucket, and the button then shows an error page until the next Apply.

## Cost

The servers, NAT gateway and public IPs cost money while they exist. The sample bucket holds about 0.2 MB and costs almost nothing.
To stop: set `AUTO_DEPLOY` to `false`, then run Destroy.
Otherwise the next push creates everything again.
