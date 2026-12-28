//! The one endpoint agents use: POST /v1/call. Only our own runtime can reach it, with POLICY_TOKEN.

use std::sync::Arc;

use axum::extract::{Request, State};
use axum::http::header::AUTHORIZATION;
use axum::middleware::{self, Next};
use axum::response::Response;
use axum::routing::{get, post};
use axum::{Json, Router};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use sqlx::PgPool;
use uuid::Uuid;

use crate::apps::Apps;
use crate::db::{self, Start};
use crate::error::Error;
use crate::tools::{Tool, Tools};
use crate::web::{Page, Web};

pub struct Policy {
    pub token: String,
    pub pool: PgPool,
    pub tools: Tools,
    pub web: Web,
    pub apps: Apps,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Call {
    pub call_id: Uuid,
    pub tenant_id: Uuid,
    pub agent_id: Uuid,
    pub card_id: Option<Uuid>,
    pub job_id: Option<Uuid>,
    pub tool: String,
    pub args: Value,
}

#[derive(Debug, Serialize)]
pub struct Answer {
    pub call_id: Uuid,
    pub provider: Option<String>,
    pub usd: f64,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub pages: Option<Vec<Page>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub data: Option<Value>,
}

pub fn router(policy: Arc<Policy>) -> Router {
    Router::new()
        .route("/v1/call", post(call))
        .route_layer(middleware::from_fn_with_state(policy.clone(), only_our_runtime))
        .route("/health", get(|| async { "ok" }))
        .with_state(policy)
}

async fn only_our_runtime(State(policy): State<Arc<Policy>>, request: Request, next: Next) -> Result<Response, Error> {
    let given = request.headers().get(AUTHORIZATION).and_then(|h| h.to_str().ok()).and_then(|h| h.strip_prefix("Bearer "));
    if policy.token.is_empty() || given != Some(policy.token.as_str()) {
        return Err(Error::Unauthorized);
    }
    Ok(next.run(request).await)
}

async fn call(State(policy): State<Arc<Policy>>, Json(call): Json<Call>) -> Result<Json<Answer>, Error> {
    if call.card_id.is_some() && call.job_id.is_some() {
        return Err(Error::BadRequest("a call is for a card or a job, not both".into()));
    }
    // In its own task, so it is still written down when the caller hangs up halfway.
    let running = tokio::spawn(async move { policy.run(call).await });
    running.await.map_err(|e| Error::Internal(e.to_string()))?.map(Json)
}

impl Policy {
    async fn run(&self, call: Call) -> Result<Answer, Error> {
        let tool = self.tools.get(&call.tool);
        let (job, settings) = match db::start(&self.pool, &call, tool).await? {
            Start::Saved(answer) => return Ok(answer),
            Start::Run(job, settings) => (job, settings),
        };
        let result = match &job {
            Some(job) => self.web.run(job, &settings.blocked_sites).await.map(|found| Answer {
                call_id: call.call_id,
                provider: Some(found.provider.into()),
                usd: found.usd,
                pages: Some(found.pages),
                data: None,
            }),
            None => self.run_app(&call, tool).await,
        };
        db::finish(&self.pool, &call, &result).await?;
        result
    }

    async fn run_app(&self, call: &Call, tool: Option<&Tool>) -> Result<Answer, Error> {
        let name = tool
            .and_then(|t| t.composio.as_deref())
            .ok_or_else(|| Error::Internal(format!("{} has no composio name in tools.json", call.tool)))?;
        let data = self.apps.run(call.tenant_id, name, &call.args).await?;
        Ok(Answer { call_id: call.call_id, provider: Some("composio".into()), usd: 0.0, pages: None, data: Some(data) })
    }
}
