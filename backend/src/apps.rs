//! The published pages. Publishing writes `<folder>/app.json`, so the bucket is
//! the list.

use crate::{App, Failure, internal};
use serde::{Deserialize, Serialize};

/// The contents of `app.json`, written by `publish/publish.py`.
#[derive(Deserialize, Serialize)]
pub struct Page {
    path: String,
    name: String,
    description: Option<String>,
    image: Option<String>,
    repository: String,
    /// ISO 8601 in UTC, so text order is time order.
    published: String,
}

/// Every page, most recently published first.
pub async fn list(app: &App) -> Result<Vec<Page>, Failure> {
    let mut folders = app
        .s3
        .list_objects_v2()
        .bucket(&app.site_bucket)
        .delimiter("/")
        .into_paginator()
        .send();
    let mut pages = Vec::new();
    while let Some(batch) = folders.try_next().await.map_err(internal)? {
        for prefix in batch.common_prefixes() {
            if let Some(page) = read(app, prefix.prefix().unwrap_or_default()).await? {
                pages.push(page);
            }
        }
    }
    pages.sort_by(|a, b| b.published.cmp(&a.published));
    Ok(pages)
}

/// One page, or `None` for a folder without a readable `app.json`.
async fn read(app: &App, folder: &str) -> Result<Option<Page>, Failure> {
    let key = format!("{folder}app.json");
    let object = match app
        .s3
        .get_object()
        .bucket(&app.site_bucket)
        .key(&key)
        .send()
        .await
    {
        Ok(object) => object,
        Err(error) if error.as_service_error().is_some_and(|e| e.is_no_such_key()) => {
            return Ok(None);
        }
        Err(error) => return Err(internal(error)),
    };
    let bytes = object.body.collect().await.map_err(internal)?.into_bytes();
    Ok(serde_json::from_slice(&bytes)
        .inspect_err(|error| lambda_http::tracing::warn!(%key, %error, "unreadable app.json"))
        .ok())
}
