# Infrastructure

```
Users -> CloudFront -> frontend server (public subnet) -> backend server (private subnet)
Users -> S3 bucket (sample photos, "Download samples" button)
```

## Layout

```
envs/dev/    main.tf connects the modules, backend.tf stores the state in S3
modules/     vpc, subnet, nat, security, ec2, cloudfront, monitoring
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

## Sample photos

The website's **Download samples** button links to `skinsight-samples.zip` in an S3 bucket named `skinsight-samples-<account id>`.
The bucket is created by hand once and is not part of Terraform, so Destroy never deletes it and the button keeps working between demos.
A bucket policy lets anyone download that one file. Nothing else can be read.
To create the bucket or change the photos, edit `samples/skinsight-samples/` in the repository root and run `samples/upload.sh` (needs the AWS CLI logged in).
The link in `frontend/src/config.js` must match the bucket name.

## Cost

The servers, NAT gateway and public IPs cost money while they exist. The sample bucket holds about 0.2 MB and costs almost nothing.
To stop: set `AUTO_DEPLOY` to `false`, then run Destroy.
Otherwise the next push creates everything again.

## Monitoring

The monitoring module creates a Route 53 health check that calls `https://<CloudFront address>/api/health` every 30 seconds, a CloudWatch alarm on its result, an SNS topic and a CloudWatch dashboard (health, website requests, error rates, server CPU and status checks). Memory is not shown because it needs an extra agent on the servers.
When the app stops answering (three failed checks) the alarm sends an email, and sends another when it recovers.
Set the repository variable `ALERT_EMAIL` to receive the emails. AWS sends one confirmation email after the first Apply and the link must be clicked.
The role also needs Route 53 health check, CloudWatch alarm and SNS permissions.
Cost: about $0.50 per month for the health check and $0.10 for the alarm. The dashboard is free (the first three are). All are deleted by Destroy.
