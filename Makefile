# FlowRoll M0 — infra + site publishing (AWS profile: bjj).
CFNLINT ?= cfn-lint
PROFILE ?= bjj
export AWS_PROFILE ?= $(PROFILE)

.PHONY: deploy infra-deploy build lint destroy help

# Build the site (exports data + vite build) into repo-root dist/.
build:
	cd web && npm run build

# Everyday re-publish: S3 sync dist/ + CloudFront invalidation.
deploy:
	./infra/publish.sh

# One-shot: CloudFormation stack + ACM cert validation (then run `make deploy`).
infra-deploy:
	./infra/deploy.sh

# Static-check the CloudFormation template.
lint:
	$(CFNLINT) infra/bjj-flowroll.yaml

# Tear down the stack (guarded).
destroy:
	./infra/destroy.sh

help:
	@echo "build         - export data + vite build into dist/"
	@echo "deploy        - sync dist/ + invalidate CloudFront"
	@echo "infra-deploy  - create/update CFN stack + validate ACM cert"
	@echo "lint          - cfn-lint the CloudFormation template"
	@echo "destroy       - delete the stack"
