//! Policy: the only way from an agent to the outside world. It holds the keys, so an agent never sees one.
//! Contract: shared/policy.schema.json. It runs only tools that read.
//!
//! One call goes through these files in order:
//! 1. `routes.rs`: is the caller our own runtime?
//! 2. `tools.rs`:  is the tool on our list (shared/tools.json)?
//! 3. `caller.rs`: which agent is this, and has it read private data?
//! 4. `rules.rs`:  may this agent use it, and is the web address fine?
//! 5. `db.rs`:     is there budget? Write down the decision, the cost and the search before anything runs
//! 6. `web.rs` or `apps.rs`: run it
//! 7. `db.rs`:     write down what came back
//!
//! `error.rs` is what the caller sees when something goes wrong.

pub mod apps;
pub mod caller;
pub mod db;
pub mod error;
pub mod routes;
pub mod rules;
pub mod tools;
pub mod web;
