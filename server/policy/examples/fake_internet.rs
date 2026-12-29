//! The real policy server, but every provider is one fake address. For agent/agents/test/policy_agents.py.
//! Needs APP_DATABASE_URL, POLICY_TOKEN and FAKE_INTERNET (for example http://host.docker.internal:58091).

use std::{env, sync::Arc, time::Duration};

use policy::apps::Apps;
use policy::routes::{Policy, router};
use policy::web::{Keys, Urls, Web};

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let fake = env::var("FAKE_INTERNET")?;
    let http = reqwest::Client::new();
    let keys = Keys { tavily: "fake".into(), firecrawl: "fake".into(), serpapi: "fake".into() };
    let urls = Urls { tavily: fake.clone(), firecrawl: format!("{fake}/fc"), serpapi: fake.clone(), arxiv: fake.clone() };
    let policy = Policy {
        token: env::var("POLICY_TOKEN")?,
        pool: sqlx::PgPool::connect(&env::var("APP_DATABASE_URL")?).await?,
        tools: policy::tools::load()?,
        web: Web::new(http.clone(), keys, urls, Duration::from_millis(100)),
        apps: Apps { http, url: format!("{fake}/composio"), key: "fake".into() },
    };
    let listener = tokio::net::TcpListener::bind("0.0.0.0:8090").await?;
    axum::serve(listener, router(Arc::new(policy))).await?;
    Ok(())
}
