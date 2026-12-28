//! Policy: the only way from an agent to the outside world. It holds the keys, so an agent never sees one.
//! Contract: shared/policy.schema.json. Today it runs tools that only read; drafts, sends and approvals come next.
//!
//! One call goes through these files in order:
//! 1. `routes.rs`: is the caller our own runtime?
//! 2. `tools.rs`:  is the tool on our list (shared/tools.json)?
//! 3. `rules.rs`:  may this agent use it, and is the web address fine?
//! 4. `db.rs`:     is there budget? Write down the decision, the cost and the search before anything runs
//! 5. `web.rs` or `apps.rs`: run it
//! 6. `db.rs`:     write down what came back
//!
//! `error.rs` is what the caller sees when something goes wrong.

pub mod apps;
pub mod db;
pub mod error;
pub mod routes;
pub mod rules;
pub mod tools;
pub mod web;
