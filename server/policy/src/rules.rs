//! May this agent do this? Plain rules, no network and no database, so they are easy to read and test.

use serde::Deserialize;
use url::{Host, Url};

use crate::error::Error;
use crate::tools::{Kind, Tool};

/// The part of the founder's settings we need (shared/company-settings.schema.json).
/// Nothing is saved until they change something, so the defaults must match
/// client/src/modules/settings/options.ts. A test checks that.
#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase", default)]
pub struct Settings {
    pub paused: bool,
    pub time_zone: String,
    pub daily_usd: f64,
    pub monthly_usd: f64,
    pub blocked_sites: Vec<String>,
}

impl Default for Settings {
    fn default() -> Self {
        Self { paused: false, time_zone: "UTC".into(), daily_usd: 5.0, monthly_usd: 100.0, blocked_sites: vec![] }
    }
}

/// What we know about the agent that is asking. All of it comes from the database, nothing from the request.
pub struct Agent {
    /// Its run has begun, has not ended, nobody asked it to stop, and the step it names is still open.
    pub working: bool,
    pub revoked: bool,
    pub role: String,
    /// Its permission for this tool's app: "read", "write", or none.
    pub permission: Option<String>,
}

/// `Err` holds the reason, in words the agent can pass on.
pub fn allowed(tool: &Tool, agent: &Agent, settings: &Settings) -> Result<(), String> {
    if agent.revoked {
        return Err("the founder has switched this agent off".into());
    }
    if !agent.working {
        return Err("this run or this step is not active, so it can't use tools".into());
    }
    if settings.paused {
        return Err("the founder has paused all agents".into());
    }
    if !tool.is_for(&agent.role) {
        return Err(format!("{} is not a tool of the {}", tool.name, agent.role));
    }
    if let Some(app) = &tool.app {
        let level = agent.permission.as_deref();
        let enough = level == Some("write") || (level == Some("read") && tool.kind == Kind::Read);
        if !enough {
            let needed = if tool.kind == Kind::Read { "read" } else { "write" };
            return Err(format!("this agent has no {needed} permission for {app}. Only the founder can give it"));
        }
    }
    if tool.kind != Kind::Read {
        return Err(format!("{} needs the founder's approval, and approvals are not built yet", tool.name));
    }
    Ok(())
}

/// Did the founder type this address? They may leave out "https://". Nothing may be added to what they typed.
pub fn typed(text: &str, address: &str) -> bool {
    let same = |word: &str| same_address(word, address) || same_address(&format!("https://{word}"), address);
    text.split_whitespace().any(|word| {
        // "(see a.org/x)," gives a.org/x, but a bracket can also belong to the address: a.org/Pune_(city)
        same(word) || word.split(|c: char| "<>()[]\"'`".contains(c)).any(|part| same(part.trim_end_matches(['.', ',', ';', ':', '!', '?'])))
    })
}

/// The same page, letter for letter once both are written the standard way.
pub fn same_address(one: &str, other: &str) -> bool {
    matches!((Url::parse(one), Url::parse(other)), (Ok(a), Ok(b)) if a == b)
}

/// Covers the site's subdomains too: blocking example.com also blocks shop.example.com.
pub fn is_blocked(url: &str, blocked_sites: &[String]) -> bool {
    let Ok(url) = Url::parse(url) else { return true };
    let host = url.host_str().unwrap_or_default().trim_end_matches('.').to_lowercase();
    blocked_sites.iter().any(|site| host == *site || host.ends_with(&format!(".{site}")))
}

/// Only normal public web pages: no addresses inside a network, no passwords in the address.
pub fn public_page(address: &str) -> Result<Url, Error> {
    let bad = || Error::BadRequest("url must be the full address of a public web page".into());
    let url = Url::parse(address).map_err(|_| bad())?;
    let public_name = match url.host() {
        Some(Host::Domain(name)) => {
            let name = name.trim_end_matches('.');
            name.contains('.') && ![".local", ".internal", ".localhost"].iter().any(|end| name.ends_with(end))
        }
        _ => false, // plain IP addresses
    };
    let ok = matches!(url.scheme(), "http" | "https") && url.username().is_empty() && url.password().is_none();
    if ok && public_name { Ok(url) } else { Err(bad()) }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::tools;

    fn ask(tool: &str, role: &str, permission: Option<&str>) -> Result<(), String> {
        let agent = Agent { revoked: false, working: true, role: role.into(), permission: permission.map(Into::into) };
        allowed(&tools::load().unwrap()[tool], &agent, &Settings::default())
    }

    #[test]
    fn apps_need_the_founders_permission() {
        assert!(ask("gmail_search", "Manager", None).is_err());
        assert!(ask("gmail_search", "Manager", Some("read")).is_ok());
        assert!(ask("gmail_search", "Manager", Some("write")).is_ok());
    }

    #[test]
    fn drafts_and_sends_are_refused() {
        assert!(ask("gmail_draft", "Manager", Some("read")).unwrap_err().contains("no write permission"));
        for tool in ["gmail_draft", "gmail_send"] {
            assert!(ask(tool, "Manager", Some("write")).unwrap_err().contains("approval"), "{tool}");
        }
    }

    #[test]
    fn everyone_searches_the_web_but_not_everyone_searches_patents() {
        for role in ["Manager", "Researcher", "Product manager", "GTM"] {
            assert!(ask("search_web", role, None).is_ok(), "{role}");
        }
        assert!(ask("search_patents", "Researcher", None).is_ok());
        assert!(ask("search_patents", "GTM", None).is_err());
    }

    #[test]
    fn pause_stops_everything() {
        let agent = Agent { revoked: false, working: true, role: "Manager".into(), permission: None };
        let settings = Settings { paused: true, ..Default::default() };
        assert!(allowed(&tools::load().unwrap()["search_web"], &agent, &settings).is_err());
    }

    #[test]
    fn a_revoked_agent_has_no_tools() {
        let agent = Agent { revoked: true, working: true, role: "Manager".into(), permission: None };
        let why = allowed(&tools::load().unwrap()["search_web"], &agent, &Settings::default()).unwrap_err();
        assert!(why.contains("switched this agent off"));
    }

    #[test]
    fn only_the_exact_address_the_founder_typed() {
        let text = "Look at (https://a.org/x?p=1), example.com/pricing. And b.org! Or https://c.org/Pune_(city)";
        for url in ["https://a.org/x?p=1", "https://example.com/pricing", "https://b.org/", "https://c.org/Pune_(city)"] {
            assert!(typed(text, url), "{url}");
        }
        for url in ["https://a.org/x?p=1&data=secret", "https://a.org/", "https://b.org/secret", "https://secret.b.org/", "https://evil.com"] {
            assert!(!typed(text, url), "{url}");
        }
    }

    #[test]
    fn a_run_that_is_over_has_no_tools() {
        let agent = Agent { revoked: false, working: false, role: "Manager".into(), permission: None };
        assert!(allowed(&tools::load().unwrap()["search_web"], &agent, &Settings::default()).is_err());
    }

    #[test]
    fn blocking_a_site_blocks_its_subdomains_only() {
        let blocked = ["example.com".to_string()];
        for url in ["https://example.com/a", "https://Shop.Example.com", "http://example.com./", "not a url"] {
            assert!(is_blocked(url, &blocked), "{url}");
        }
        for url in ["https://notexample.com", "https://example.com.org", "https://x.org/?u=example.com"] {
            assert!(!is_blocked(url, &blocked), "{url}");
        }
    }

    #[test]
    fn only_public_pages_can_be_read() {
        assert!(public_page("https://example.com/a?b=1").is_ok());
        for url in [
            "http://localhost:3000", "http://127.0.0.1", "http://169.254.169.254/latest", "http://[::1]/", "http://2130706433/",
            "http://db.internal", "file:///etc/passwd", "https://me:secret@example.com", "example.com", "",
        ] {
            assert!(public_page(url).is_err(), "{url}");
        }
    }

    #[test]
    fn defaults_match_the_settings_page() {
        let page = include_str!("../../../client/src/modules/settings/options.ts");
        let ours = Settings::default();
        for line in [
            format!("paused: {},", ours.paused),
            format!("timeZone: \"{}\",", ours.time_zone),
            format!("dailyUsd: {},", ours.daily_usd),
            format!("monthlyUsd: {},", ours.monthly_usd),
            "blockedSites: [],".into(),
        ] {
            assert!(page.contains(&line), "options.ts no longer says {line}");
        }
    }
}
