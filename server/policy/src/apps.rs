//! Runs a tool of a connected app (Gmail, Notion, ...) through Composio, which holds the company's logins.
//! The tenant is Composio's "user", as in client/src/modules/connections/server.ts, so one company can
//! never reach the accounts of another.

use std::time::Duration;

use serde::Deserialize;
use serde_json::{Value, json};
use uuid::Uuid;

use crate::error::Error;

pub struct Apps {
    pub http: reqwest::Client,
    pub url: String,
    pub key: String,
}

#[derive(Deserialize)]
struct Reply {
    successful: bool,
    #[serde(default)]
    data: Value,
    error: Option<String>,
}

impl Apps {
    pub async fn run(&self, tenant: Uuid, tool: &str, args: &Value) -> Result<Value, Error> {
        if self.key.is_empty() {
            return Err(Error::Provider("COMPOSIO_API_KEY is not set".into()));
        }
        let failed = |why: String| Error::Provider(format!("the app did not answer: {why}"));
        let reply = self
            .http
            .post(format!("{}/tools/execute/{tool}", self.url))
            .header("x-api-key", &self.key)
            .timeout(Duration::from_secs(60))
            .json(&json!({ "user_id": tenant, "arguments": args }))
            .send()
            .await
            .map_err(|e| failed(e.without_url().to_string()))?;
        let status = reply.status();
        if !status.is_success() {
            // Composio explains itself here, for example "no connected account": useful for us, too much for a model
            let body = reply.text().await.unwrap_or_default();
            tracing::warn!(tool, %status, body, "composio");
            return Err(failed(format!("Composio said {status}. Is the app connected?")));
        }
        let reply: Reply = reply.json().await.map_err(|e| failed(e.without_url().to_string()))?;
        if !reply.successful {
            let why: String = reply.error.unwrap_or_default().chars().take(300).collect();
            return Err(failed(why));
        }
        Ok(reply.data)
    }
}
