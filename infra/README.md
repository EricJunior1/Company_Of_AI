# infra

- `docker-compose.yml`: local stack (Postgres+pgvector, Temporal, and the optional policy server; Temporal Cloud when `TEMPORAL_*` is set in `.env`).
- Terraform for AWS (VPC, ECS Fargate, RDS, ElastiCache, S3, CloudFront, KMS).
- Load tests (k6) and chaos scripts live here too, since they prove the scale claims.
