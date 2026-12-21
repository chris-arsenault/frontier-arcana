//! The Frontier Arcana function URL: `POST /sample` asks Claude, `GET /apps`
//! lists the published pages. AWS has already checked the caller's guest
//! credentials and adds the CORS headers.

mod apps;
mod limits;
mod sample;

use anthropic::platforms::bedrock_mantle::{Client, ClientBuilder};
use lambda_http::http::{Method, StatusCode};
use lambda_http::request::RequestContext;
use lambda_http::{Body, Error, Request, RequestExt, Response, run, service_fn, tracing};
use serde::Serialize;
use std::env;
use std::time::Duration;

struct App {
    claude: Client,
    dynamodb: aws_sdk_dynamodb::Client,
    s3: aws_sdk_s3::Client,
    limits_table: String,
    site_bucket: String,
}

/// An error the page sees, with the `code` a Claude artifact's `sample` gives.
#[derive(Debug, Serialize)]
struct Failure {
    #[serde(skip)]
    status: StatusCode,
    code: &'static str,
    message: &'static str,
}

const fn failure(status: StatusCode, code: &'static str, message: &'static str) -> Failure {
    Failure {
        status,
        code,
        message,
    }
}

/// Logs `error` and hides its detail from the page.
fn internal(error: impl std::fmt::Debug) -> Failure {
    tracing::error!(?error, "request failed");
    failure(
        StatusCode::BAD_GATEWAY,
        "upstream_error",
        "Something went wrong, try again",
    )
}

/// Answers function URL requests until Lambda stops the process.
///
/// # Errors
///
/// Returns an error if a setting is missing or the Lambda runtime stops.
pub async fn serve() -> Result<(), Error> {
    tracing::init_default_subscriber();
    let config = aws_config::load_from_env().await;
    let app = App {
        claude: ClientBuilder::from_env()
            .timeout(Duration::from_secs(100))
            .build()?,
        dynamodb: aws_sdk_dynamodb::Client::new(&config),
        s3: aws_sdk_s3::Client::new(&config),
        limits_table: env::var("LIMITS_TABLE")?,
        site_bucket: env::var("SITE_BUCKET")?,
    };
    run(service_fn(|request: Request| handle(&app, request))).await
}

async fn handle(app: &App, request: Request) -> Result<Response<Body>, Error> {
    let answer = match (request.method(), request.uri().path()) {
        (&Method::POST, "/sample") => ask(app, &request).await.map(|r| serde_json::to_string(&r)),
        (&Method::GET, "/apps") => apps::list(app).await.map(|r| serde_json::to_string(&r)),
        _ => Err(failure(
            StatusCode::NOT_FOUND,
            "invalid_request",
            "No such endpoint",
        )),
    };
    let (status, body) = match answer {
        Ok(body) => (StatusCode::OK, body?),
        Err(failure) => (failure.status, serde_json::to_string(&failure)?),
    };
    Ok(Response::builder()
        .status(status)
        .header("content-type", "application/json")
        .header("cache-control", "no-store")
        .body(Body::Text(body))?)
}

async fn ask(app: &App, request: &Request) -> Result<sample::Reply, Failure> {
    let params = sample::params(request.body())?;
    let visitor = source_ip(request).ok_or_else(|| internal("no source address"))?;
    limits::count(app, &visitor).await?;
    let message = app.claude.messages().create(params).await;
    sample::reply(message)
}

fn source_ip(request: &Request) -> Option<String> {
    let RequestContext::ApiGatewayV2(context) = request.request_context_ref()?;
    context.http.source_ip.clone()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_a_signed_function_url_request() {
        let request = lambda_http::request::from_str(include_str!("../tests/event.json")).unwrap();
        assert_eq!(request.method(), Method::POST);
        assert_eq!(request.uri().path(), "/sample");
        assert_eq!(source_ip(&request).as_deref(), Some("203.0.113.7"));
        assert!(sample::params(request.body()).is_ok());
    }
}
