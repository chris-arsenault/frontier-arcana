//! Request counts in DynamoDB: one per visitor and hour, one for the whole site
//! and day (UTC). The table deletes old counts by itself.

use crate::{App, Failure, failure, internal};
use aws_sdk_dynamodb::types::AttributeValue;
use lambda_http::http::StatusCode;
use std::time::{SystemTime, UNIX_EPOCH};

/// A visitor is a network address, so people on one network share this.
const PER_VISITOR_HOUR: u32 = 20;
/// This is what caps the Bedrock bill.
const PER_SITE_DAY: u32 = 500;
const HOUR: u64 = 3600;
const DAY: u64 = 24 * HOUR;

/// Counts one request, or fails when a limit is reached.
pub async fn count(app: &App, visitor: &str) -> Result<(), Failure> {
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(internal)?
        .as_secs();
    let limited = |message| failure(StatusCode::TOO_MANY_REQUESTS, "rate_limited", message);
    if !add(
        app,
        format!("visitor#{visitor}#{}", now / HOUR),
        PER_VISITOR_HOUR,
        now,
    )
    .await?
    {
        return Err(limited("That's all the Claude requests for this hour"));
    }
    if !add(app, format!("site#{}", now / DAY), PER_SITE_DAY, now).await? {
        return Err(limited(
            "Frontier Arcana is out of Claude requests for today",
        ));
    }
    Ok(())
}

/// Adds one to the count `id` and returns true, or false if it is at `limit`.
async fn add(app: &App, id: String, limit: u32, now: u64) -> Result<bool, Failure> {
    let result = app
        .dynamodb
        .update_item()
        .table_name(&app.limits_table)
        .key("id", AttributeValue::S(id))
        .update_expression("ADD requests :one SET expires_at = :expires_at")
        .condition_expression("attribute_not_exists(requests) OR requests < :limit")
        .expression_attribute_values(":one", AttributeValue::N("1".into()))
        .expression_attribute_values(":limit", AttributeValue::N(limit.to_string()))
        .expression_attribute_values(":expires_at", AttributeValue::N((now + DAY).to_string()))
        .send()
        .await;
    match result {
        Ok(_) => Ok(true),
        Err(error)
            if error
                .as_service_error()
                .is_some_and(|e| e.is_conditional_check_failed_exception()) =>
        {
            Ok(false)
        }
        Err(error) => Err(internal(error)),
    }
}
