//! The list of tools, read from shared/tools.json when we compile. A tool that is not on it can't be used.

use std::collections::HashMap;

use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Kind {
    Read,
    Draft,
    Edit,
    Send,
    Post,
    Signup,
    Spend,
    Delete,
}

/// `"all"` or a list of roles.
#[derive(Debug, Clone, Deserialize)]
#[serde(untagged)]
pub enum Roles {
    Everyone(String),
    Only(Vec<String>),
}

#[derive(Debug, Clone, Deserialize)]
pub struct Tool {
    pub name: String,
    pub kind: Kind,
    pub roles: Roles,
    /// The connected app it needs, such as "gmail". None for our own web tools.
    pub app: Option<String>,
    /// What Composio calls it.
    pub composio: Option<String>,
}

impl Tool {
    pub fn is_for(&self, role: &str) -> bool {
        match &self.roles {
            Roles::Everyone(word) => word == "all",
            Roles::Only(roles) => roles.iter().any(|r| r.eq_ignore_ascii_case(role)),
        }
    }
}

pub type Tools = HashMap<String, Tool>;

pub fn load() -> Result<Tools, serde_json::Error> {
    #[derive(Deserialize)]
    struct File {
        tools: Vec<Tool>,
    }
    let file: File = serde_json::from_str(include_str!("../../../shared/tools.json"))?;
    Ok(file.tools.into_iter().map(|tool| (tool.name.clone(), tool)).collect())
}
