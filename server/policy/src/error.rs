//! What the caller gets when a call does not work. `message` is safe to show to a model: it never holds a key.

use axum::Json;
use axum::http::StatusCode;
use axum::response::{IntoResponse, Response};
use serde_json::json;

#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("{0}")]
    BadRequest(String),
    #[error("bad token")]
    Unauthorized,
    #[error("{0}")]
    Refused(String),
    #[error("{0}")]
    OverBudget(String),
    #[error("this call is still running")]
    InProgress,
    #[error("{0}")]
    Provider(String),
    #[error("database: {0}")]
    Database(#[from] sqlx::Error),
    #[error("internal: {0}")]
    Internal(String),
}

impl IntoResponse for Error {
    fn into_response(self) -> Response {
        let (status, name) = match &self {
            Error::BadRequest(_) => (StatusCode::BAD_REQUEST, "bad_request"),
            Error::Unauthorized => (StatusCode::UNAUTHORIZED, "unauthorized"),
            Error::Refused(_) => (StatusCode::FORBIDDEN, "refused"),
            Error::OverBudget(_) => (StatusCode::TOO_MANY_REQUESTS, "over_budget"),
            Error::InProgress => (StatusCode::CONFLICT, "in_progress"),
            Error::Provider(_) => (StatusCode::BAD_GATEWAY, "provider_error"),
            Error::Database(_) | Error::Internal(_) => (StatusCode::INTERNAL_SERVER_ERROR, "internal"),
        };
        let message = if name == "internal" {
            tracing::error!(error = %self, "call failed");
            "something went wrong on our side".into()
        } else {
            self.to_string()
        };
        (status, Json(json!({ "error": name, "message": message }))).into_response()
    }
}
