//! What we read and write around a call. Always as one tenant, so row-level security hides everyone else.
//!
//! `start` decides and writes everything down before the call runs. `finish` adds what came back.

use serde_json::{Value, json};
use sqlx::types::Json;
use sqlx::{PgPool, Postgres, Transaction};
use uuid::Uuid;

use crate::caller::{self, Caller};
use crate::error::Error;
use crate::routes::{Answer, Call};
use crate::rules::{self, Settings};
use crate::tools::{Kind, Tool};
use crate::web::{Job, Page};

pub type Tx = Transaction<'static, Postgres>;

pub enum Start {
    /// Go ahead. The job is only there for web tools.
    Run(Option<Job>, Settings),
    /// This exact call ran before: here is its answer.
    Saved(Answer),
}

async fn as_tenant(pool: &PgPool, tenant: Uuid) -> Result<Tx, sqlx::Error> {
    let mut tx = pool.begin().await?;
    // `true` = only for this transaction, so the next user of this connection starts clean
    sqlx::query_scalar!("SELECT set_config('app.tenant_id', $1, true)", tenant.to_string()).fetch_one(&mut *tx).await?;
    Ok(tx)
}

pub async fn start(pool: &PgPool, call: &Call, tool: Option<&Tool>) -> Result<Start, Error> {
    let mut tx = as_tenant(pool, call.tenant_id).await?;
    // Calls of one company decide one after the other. Otherwise five searches at once would each see the
    // same money left, and spend it five times.
    let lock = format!("budget:{}", call.tenant_id);
    sqlx::query!("SELECT pg_advisory_xact_lock(hashtextextended($1, 0))", lock).execute(&mut *tx).await?;

    // After the lock: a permission that was taken away while we waited counts.
    let caller = match caller::find(&mut tx, call, tool).await {
        Err(Error::Refused(why)) => {
            audit(&mut tx, call, tool, None, Some(&why)).await?;
            tx.commit().await?;
            return Err(Error::Refused(why));
        }
        found => found?,
    };
    let decision = decide(&mut tx, call, tool, &caller).await;
    match &decision {
        Ok(Start::Saved(_)) => {}
        Ok(Start::Run(..)) => audit(&mut tx, call, tool, Some(&caller), None).await?,
        // a refusal is written down too
        Err(Error::Refused(why) | Error::OverBudget(why) | Error::BadRequest(why)) => audit(&mut tx, call, tool, Some(&caller), Some(why)).await?,
        Err(_) => return decision, // nothing to keep
    }
    tx.commit().await?;
    decision
}

async fn decide(tx: &mut Tx, call: &Call, tool: Option<&Tool>, caller: &Caller) -> Result<Start, Error> {
    let tool = tool.ok_or_else(|| Error::Refused("this tool does not exist".into()))?;
    let settings = sqlx::query_scalar!("SELECT settings AS \"s: Json<Settings>\" FROM company_settings")
        .fetch_optional(&mut **tx)
        .await?
        .map(|Json(settings)| settings)
        .unwrap_or_default();
    rules::allowed(tool, &caller.agent, &settings).map_err(Error::Refused)?;

    let job = match tool.app {
        Some(_) => None,
        None => Some(Job::new(&tool.name, &call.args, &settings.blocked_sites)?),
    };
    if let Some(job) = &job
        && let Some(saved) = earlier(tx, call, caller, job).await?
    {
        return Ok(Start::Saved(saved));
    }
    if let Some(Job::Read { url }) = &job
        && caller.read_private
    {
        caller::check_address(tx, caller, url).await?;
    }
    let most_usd = job.as_ref().map_or(0.0, Job::most_usd); // app calls are free up to Composio's plan
    check_budget(tx, call, caller, &settings, most_usd).await?;
    reserve(tx, call, caller, job.as_ref(), most_usd).await?;
    if tool.app.is_some() {
        caller::mark_private(tx, caller).await?; // before the call runs, so a crash can't lose it
    }
    Ok(Start::Run(job, settings))
}

/// The answer of an earlier try with the same call id, if there is one.
async fn earlier(tx: &mut Tx, call: &Call, caller: &Caller, job: &Job) -> Result<Option<Answer>, Error> {
    let Some(row) = sqlx::query!(
        "SELECT w.run_id, w.tool, w.query, w.status, w.provider, w.pages AS \"pages: Json<Vec<Page>>\", u.usd::float8 AS \"usd!\",
                w.created_at > now() - interval '3 minutes' AS \"recent!\"
           FROM web_calls w JOIN usage u ON u.tenant_id = w.tenant_id AND u.id = w.id WHERE w.id = $1",
        call.call_id
    )
    .fetch_optional(&mut **tx)
    .await?
    else {
        return Ok(None);
    };
    if row.run_id != Some(caller.run_id) || row.tool != call.tool || row.query != job.what() {
        return Err(Error::BadRequest("this call_id was used for a different call".into()));
    }
    match row.status.as_str() {
        "succeeded" => Ok(Some(Answer {
            call_id: call.call_id,
            provider: row.provider,
            usd: row.usd,
            pages: Some(row.pages.0),
            data: None,
        })),
        "running" if row.recent => Err(Error::InProgress),
        _ => Ok(None), // it failed, or we crashed. Reading again does no harm
    }
}

async fn check_budget(tx: &mut Tx, call: &Call, caller: &Caller, settings: &Settings, most_usd: f64) -> Result<(), Error> {
    let spent = sqlx::query!(
        "SELECT coalesce(sum(usd), 0)::float8 AS \"month!\",
                coalesce(sum(usd) FILTER (WHERE created_at >= date_trunc('day', now(), $1)), 0)::float8 AS \"today!\"
           FROM usage WHERE created_at >= date_trunc('month', now(), $1) AND id <> $2",
        settings.time_zone,
        call.call_id
    )
    .fetch_one(&mut **tx)
    .await?;
    if spent.today + most_usd > settings.daily_usd {
        return Err(Error::OverBudget("today's budget is used up. Only the founder can raise it".into()));
    }
    if spent.month + most_usd > settings.monthly_usd {
        return Err(Error::OverBudget("this month's budget is used up. Only the founder can raise it".into()));
    }

    let Some(card) = caller.card_id else { return Ok(()) };
    let limit = sqlx::query!(
        "SELECT (c.budget->>'usd')::float8 AS usd, (c.budget->>'tool_calls')::int8 AS tool_calls,
                (SELECT coalesce(sum(u.usd), 0)::float8 FROM usage u WHERE u.card_id = c.id AND u.id <> $2) AS \"spent!\",
                (SELECT count(*) FROM usage u WHERE u.card_id = c.id AND u.kind = 'tool' AND u.id <> $2) AS \"calls!\"
           FROM cards c WHERE c.id = $1",
        card,
        call.call_id
    )
    .fetch_optional(&mut **tx)
    .await?
    .ok_or_else(|| Error::BadRequest("this company has no such card".into()))?;
    if limit.usd.is_some_and(|usd| limit.spent + most_usd > usd) || limit.tool_calls.is_some_and(|most| limit.calls >= most) {
        return Err(Error::OverBudget("this card's budget is used up".into()));
    }
    Ok(())
}

/// The same call id again is a retry of the same call. For another call it is refused, or it would erase what
/// the first one cost. Counts the most the call can cost from now on, and shows the search as running.
async fn reserve(tx: &mut Tx, call: &Call, caller: &Caller, job: Option<&Job>, most_usd: f64) -> Result<(), Error> {
    let reserved = sqlx::query!(
        "INSERT INTO usage (tenant_id, id, agent_id, card_id, kind, name, usd, run_id, agent_version, turn, place)
         VALUES ($1, $2, $3, $4, 'tool', $5, $6::float8::numeric, $7, $8, $9, $10)
         ON CONFLICT (tenant_id, id) DO UPDATE SET usd = EXCLUDED.usd, reserved = true
          WHERE usage.run_id = EXCLUDED.run_id AND usage.name = EXCLUDED.name",
        call.tenant_id,
        call.call_id,
        caller.agent_id,
        caller.card_id,
        call.tool,
        most_usd,
        caller.run_id,
        caller.version,
        call.turn,
        call.place
    )
    .execute(&mut **tx)
    .await?;
    if reserved.rows_affected() == 0 {
        return Err(Error::BadRequest("this call_id was used for a different call".into()));
    }
    if let Some(job) = job {
        sqlx::query!(
            "INSERT INTO web_calls (tenant_id, id, agent_id, card_id, tool, query, run_id, agent_version, turn, place)
             VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
             ON CONFLICT (tenant_id, id) DO UPDATE SET status = 'running', error = NULL, finished_at = NULL",
            call.tenant_id,
            call.call_id,
            caller.agent_id,
            caller.card_id,
            call.tool,
            job.what(),
            caller.run_id,
            caller.version,
            call.turn,
            call.place
        )
        .execute(&mut **tx)
        .await?;
    }
    Ok(())
}

/// The log keeps what you may have to explain later, not every call:
/// - every action that changes something in an app
/// - reading an app: once per run and app
/// - a refusal: once per run, tool and reason
///
/// Searches and opened pages are in web_calls, every step is in run_steps. The arguments stay out of the log,
/// because they can hold private words. No caller: the company has no such run, or does not exist itself, and
/// then nothing is written.
async fn audit(tx: &mut Tx, call: &Call, tool: Option<&Tool>, caller: Option<&Caller>, refused: Option<&str>) -> Result<(), sqlx::Error> {
    let app = tool.and_then(|t| t.app.as_deref());
    let reading = refused.is_none() && tool.is_some_and(|t| t.kind == Kind::Read);
    if reading && app.is_none() {
        return Ok(());
    }
    let once = reading || refused.is_some();
    sqlx::query!(
        "INSERT INTO audit_log (tenant_id, actor, action, decision, reason, detail)
         SELECT id, $2, $3, $4, $5, $6 FROM tenants
          WHERE id = $1 AND NOT ($7 AND EXISTS (
                SELECT FROM audit_log l WHERE l.tenant_id = $1 AND l.detail->>'run_id' = $8 AND l.decision = $4
                   AND CASE WHEN $4 = 'refused' THEN l.action = $3 AND l.reason = $5
                       ELSE l.detail->>'app' = $9 AND l.detail->>'kind' = 'read' END))",
        call.tenant_id,
        caller.map_or("unknown".into(), |c| format!("agent:{}", c.agent_id)),
        call.tool,
        if refused.is_some() { "refused" } else { "allowed" },
        refused.unwrap_or_default(),
        json!({ "call_id": call.call_id, "run_id": call.run_id, "version": caller.map(|c| c.version), "turn": call.turn, "place": call.place,
                "card_id": caller.map(|c| c.card_id), "app": app, "kind": tool.map(|t| t.kind) }),
        once,
        call.run_id.to_string(),
        app
    )
    .execute(&mut **tx)
    .await?;
    Ok(())
}

pub async fn finish(pool: &PgPool, call: &Call, result: &Result<Answer, Error>) -> Result<(), Error> {
    let mut tx = as_tenant(pool, call.tenant_id).await?;
    let (status, provider, usd, pages, error) = match result {
        Ok(answer) => ("succeeded", answer.provider.clone(), answer.usd, json!(answer.pages.as_deref().unwrap_or_default()), None),
        Err(error) => ("failed", None, error.usd(), Value::Array(vec![]), Some(error.to_string())),
    };
    sqlx::query!(
        "UPDATE usage SET usd = $2::float8::numeric, provider = $3, reserved = false WHERE id = $1",
        call.call_id,
        usd,
        provider
    )
    .execute(&mut *tx)
    .await?;
    sqlx::query!(
        "UPDATE web_calls SET status = $2, provider = $3, pages = $4, error = $5, finished_at = now() WHERE id = $1",
        call.call_id,
        status,
        provider,
        pages,
        error
    )
    .execute(&mut *tx)
    .await?;
    tx.commit().await?;
    Ok(())
}
