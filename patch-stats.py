#!/usr/bin/env python3
"""Add lightweight read-only /health and /stats JSON endpoints to webclaw-mcp."""
from pathlib import Path

main_rs = Path("crates/webclaw-mcp/src/main.rs")
src = main_rs.read_text(encoding="utf-8")

old_router = '    let app = axum::Router::new().nest_service("/mcp", service);'
assert old_router in src, "expected /mcp router line not found in main.rs"

old_return = """    match token {
        Some(token) => {
            let token: Arc<str> = token.into();
            app.layer(axum::middleware::from_fn(
                move |request: Request, next: Next| require_token(token.clone(), request, next),
            ))
        }
        None => app,
    }"""
assert old_return in src, "expected token middleware block not found in main.rs"

new_block = """    let started_at = std::time::Instant::now();
    let mcp_requests = Arc::new(std::sync::atomic::AtomicU64::new(0));
    let count_ref = mcp_requests.clone();
    let app = axum::Router::new()
        .nest_service("/mcp", service)
        .layer(axum::middleware::from_fn(
            move |request: Request, next: Next| {
                let c = count_ref.clone();
                async move {
                    c.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                    next.run(request).await
                }
            },
        ));
    let mcp_app = match token {
        Some(token) => {
            let token: Arc<str> = token.into();
            app.layer(axum::middleware::from_fn(
                move |request: Request, next: Next| require_token(token.clone(), request, next),
            ))
        }
        None => app,
    };
    let stats_handler = move || {
        let uptime_sec = started_at.elapsed().as_secs();
        let reqs = mcp_requests.load(std::sync::atomic::Ordering::Relaxed);
        let version = env!("CARGO_PKG_VERSION");
        async move {
            (
                StatusCode::OK,
                [(header::CONTENT_TYPE, "application/json")],
                format!(
                    r#"{{"status":"ok","version":"{version}","uptime_sec":{uptime_sec},"mcp_requests":{reqs}}}"#
                ),
            )
        }
    };
    axum::Router::new()
        .route("/health", axum::routing::get(stats_handler.clone()))
        .route("/stats", axum::routing::get(stats_handler))
        .merge(mcp_app)"""

src = src.replace(old_router, "", 1)
src = src.replace(old_return, new_block, 1)
main_rs.write_text(src, encoding="utf-8")
print("Patched crates/webclaw-mcp/src/main.rs with /health and /stats")
