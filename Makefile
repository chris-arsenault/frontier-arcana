.PHONY: ci deploy

ci:
	cd backend && cargo fmt --check
	cd backend && cargo clippy --locked --all-targets -- -D warnings -W clippy::cognitive_complexity
	cd backend && cargo test --locked --lib
	cd publish && python3 -B -m unittest
	terraform fmt -check -recursive infrastructure/terraform

deploy:
	./scripts/deploy.sh
