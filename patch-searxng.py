#!/usr/bin/env python3
"""Add optional SEARXNG_URL search backend support to webclaw-fetch and webclaw-mcp."""
from pathlib import Path

# 1. Add search_searxng() and parse_searxng_results() to crates/webclaw-fetch/src/search.rs
search_rs = Path("crates/webclaw-fetch/src/search.rs")
src = search_rs.read_text(encoding="utf-8")

marker = "pub async fn search("
assert marker in src, "expected pub async fn search( in search.rs"

searxng_code = """/// Search via a self-hosted SearXNG instance (`SEARXNG_URL`) using its JSON API.
///
/// Uses a plain wreq client without public-IP SSRF filtering so cluster-internal
/// service URLs (e.g. `http://hermes-searxng.hermes.svc.cluster.local`) work.
/// With `scrape` enabled, top results are fetched and extracted concurrently.
pub async fn search_searxng(
    client: &FetchClient,
    base_url: &str,
    query: &str,
    opts: &SearchOptions,
) -> Result<Vec<SearchResult>, FetchError> {
    let num = opts.num_results.clamp(1, 10);
    let trimmed = base_url.trim().trim_end_matches('/');
    let mut url = url::Url::parse(&format!("{trimmed}/search"))
        .map_err(|e| FetchError::Build(format!("invalid SEARXNG_URL: {e}")))?;
    {
        let mut pairs = url.query_pairs_mut();
        pairs.append_pair("q", query);
        pairs.append_pair("format", "json");
        if let Some(lang) = opts.lang.as_deref()
            && !lang.trim().is_empty()
        {
            pairs.append_pair("language", lang.trim());
        }
    }

    let http = wreq::Client::builder()
        .timeout(Duration::from_secs(10))
        .build()
        .map_err(|e| FetchError::Build(format!("failed to build searxng client: {e}")))?;

    let resp = http
        .get(url.as_str())
        .header("Accept", "application/json")
        .send()
        .await?;

    const MAX_SEARXNG_BODY_BYTES: u64 = 10 * 1024 * 1024;
    let status = resp.status();
    let bytes = crate::client::read_wreq_body_capped(resp, MAX_SEARXNG_BODY_BYTES).await?;
    if !status.is_success() {
        let code = status.as_u16();
        let text = String::from_utf8_lossy(&bytes);
        return Err(FetchError::Build(format!("searxng returned {code}: {text}")));
    }

    let json = serde_json::from_slice::<Value>(&bytes)
        .map_err(|e| FetchError::BodyDecode(format!("searxng response parse error: {e}")))?;

    let mut results = parse_searxng_results(&json, num);
    if opts.scrape && !results.is_empty() {
        scrape_results(client, &mut results).await;
    }

    Ok(results)
}

/// Parse the `results` array of a SearXNG JSON response into [`SearchResult`]s.
pub fn parse_searxng_results(response: &Value, max_results: usize) -> Vec<SearchResult> {
    let Some(items) = response.get("results").and_then(|v| v.as_array()) else {
        return Vec::new();
    };

    items
        .iter()
        .filter_map(|item| {
            let title = item.get("title")?.as_str()?.to_string();
            let link = item.get("url")?.as_str()?.to_string();
            let snippet = item
                .get("content")
                .and_then(|v| v.as_str())
                .unwrap_or("")
                .to_string();
            Some(SearchResult {
                title,
                link,
                snippet,
                position: 0,
                content: None,
            })
        })
        .take(max_results)
        .enumerate()
        .map(|(i, mut r)| {
            r.position = i + 1;
            r
        })
        .collect()
}

"""

search_rs.write_text(src.replace(marker, searxng_code + marker, 1), encoding="utf-8")

# 2. Re-export search_searxng from crates/webclaw-fetch/src/lib.rs
lib_rs = Path("crates/webclaw-fetch/src/lib.rs")
lib_src = lib_rs.read_text(encoding="utf-8")
old_export = "pub use search::{SearchOptions, SearchResult, parse_serper_organic, search};"
assert old_export in lib_src, "expected search re-export line not found in lib.rs"
new_export = (
    "pub use search::{SearchOptions, SearchResult, parse_searxng_results, "
    "parse_serper_organic, search, search_searxng};"
)
lib_rs.write_text(lib_src.replace(old_export, new_export, 1), encoding="utf-8")

# 3. Wire SEARXNG_URL into webclaw-mcp's search tool
server_rs = Path("crates/webclaw-mcp/src/server.rs")
srv_src = server_rs.read_text(encoding="utf-8")
old_hosted = "        // Hosted path: the webclaw cloud API."
assert old_hosted in srv_src, "expected hosted path comment not found in server.rs"

searxng_branch = """        // Local self-hosted path: SearXNG JSON API.
        if let Ok(searxng_url) = std::env::var("SEARXNG_URL")
            && !searxng_url.trim().is_empty()
        {
            let opts = webclaw_fetch::SearchOptions {
                num_results: params.num_results.unwrap_or(5) as usize,
                country: params.country.clone(),
                lang: params.lang.clone(),
                scrape: params.scrape.unwrap_or(false),
            };
            let results = webclaw_fetch::search_searxng(
                self.fetch_client.as_ref(),
                &searxng_url,
                &params.query,
                &opts,
            )
            .await
            .map_err(|e| format!("search error: {e}"))?;

            let mut output = format!("Found {} results:\\n\\n", results.len());
            for r in &results {
                let _ = writeln!(output, "{}. {}\\n   {}", r.position, r.title, r.link);
                if !r.snippet.is_empty() {
                    let _ = writeln!(output, "   {}", r.snippet);
                }
                if let Some(ref content) = r.content {
                    let _ = writeln!(output, "\\n{content}");
                }
                output.push('\\n');
            }
            return Ok(output);
        }

        // Hosted path: the webclaw cloud API."""

srv_src = srv_src.replace(old_hosted, searxng_branch, 1)

old_err = (
    '            "Search requires a search backend: set SERPER_API_KEY for local search \\\n'
    '             (get one free at serper.dev), or WEBCLAW_API_KEY for the hosted API.",'
)
assert old_err in srv_src, "expected search backend error string not found in server.rs"
new_err = (
    '            "Search requires a search backend: set SERPER_API_KEY or SEARXNG_URL \\\n'
    '             for local search, or WEBCLAW_API_KEY for the hosted API.",'
)
srv_src = srv_src.replace(old_err, new_err, 1)
server_rs.write_text(srv_src, encoding="utf-8")

print("Patched webclaw-fetch and webclaw-mcp with SEARXNG_URL support")
