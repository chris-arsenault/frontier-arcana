//! The conversation a page sends, answered by Claude. The page chooses only the
//! messages; the model and the reply length are fixed here.

use crate::{Failure, failure, internal};
use anthropic::types::messages::{Message, MessageCreateParams, MessageParam, StopReason};
use anthropic::{ApiErrorKind, CallError};
use lambda_http::http::StatusCode;
use serde::{Deserialize, Serialize};

/// The permission in `infrastructure/terraform/api.tf` names the same model.
const MODEL: &str = "global.anthropic.claude-haiku-5-5";
const MAX_TOKENS: i64 = 8192;
/// Together with the site's daily limit, this bounds the daily cost.
/// `client/claude.js` reports the same number to pages.
const MAX_PROMPT_BYTES: usize = 64 * 1024;

#[derive(Deserialize)]
struct Conversation {
    messages: Vec<Turn>,
}

#[derive(Deserialize)]
struct Turn {
    role: Role,
    content: String,
}

#[derive(Deserialize, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
enum Role {
    User,
    Assistant,
}

#[derive(Debug, Serialize, PartialEq, Eq)]
pub struct Reply {
    text: String,
    truncated: bool,
}

const fn invalid(message: &'static str) -> Failure {
    failure(StatusCode::BAD_REQUEST, "invalid_request", message)
}

pub fn params(body: &[u8]) -> Result<MessageCreateParams, Failure> {
    let Conversation { messages: turns } = serde_json::from_slice(body)
        .map_err(|_| invalid("messages must be a list of user and assistant turns"))?;
    if turns.iter().map(|turn| turn.content.len()).sum::<usize>() > MAX_PROMPT_BYTES {
        return Err(failure(
            StatusCode::PAYLOAD_TOO_LARGE,
            "prompt_too_large",
            "The prompt is over 64 KiB",
        ));
    }
    if turns.last().is_none_or(|turn| turn.role != Role::User) {
        return Err(invalid("The last turn must be the user's"));
    }
    if turns.iter().any(|turn| turn.content.trim().is_empty()) {
        return Err(invalid("Every turn needs text"));
    }
    let messages = turns.into_iter().map(|turn| match turn.role {
        Role::User => MessageParam::user(turn.content),
        Role::Assistant => MessageParam::assistant(turn.content),
    });
    Ok(MessageCreateParams::new(MODEL, messages, MAX_TOKENS))
}

pub fn reply(message: Result<Message, CallError>) -> Result<Reply, Failure> {
    let message = message.map_err(call_failure)?;
    if message.stop_reason == Some(StopReason::Refusal) {
        return Err(failure(
            StatusCode::UNPROCESSABLE_ENTITY,
            "refused",
            "Claude declined this request",
        ));
    }
    let text = message.text().to_string();
    if text.trim().is_empty() {
        return Err(failure(
            StatusCode::BAD_GATEWAY,
            "empty_completion",
            "Claude wrote no text",
        ));
    }
    Ok(Reply {
        text,
        truncated: message.stop_reason == Some(StopReason::MaxTokens),
    })
}

fn call_failure(error: CallError) -> Failure {
    match &error {
        CallError::Api(api) if api.kind() == ApiErrorKind::RateLimit => failure(
            StatusCode::TOO_MANY_REQUESTS,
            "rate_limited",
            "Claude is busy, try again later",
        ),
        _ => internal(error),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use anthropic::transport::mock::MockHttpClient;
    use serde_json::{Value, json};

    #[tokio::test]
    async fn asks_the_fixed_model_whatever_the_page_sends() {
        let api = MockHttpClient::new();
        api.push_message(Message::mock("The Tower falls."));
        let body = json!({
            "model": "claude-opus-5-5",
            "messages": [
                { "role": "user", "content": "Read my cards" },
                { "role": "assistant", "content": "The Moon." },
                { "role": "user", "content": "And then?" },
            ],
        });
        let params = params(body.to_string().as_bytes()).unwrap();
        let answer = reply(api.client().messages().create(params).await).unwrap();
        assert_eq!(
            answer,
            Reply {
                text: "The Tower falls.".into(),
                truncated: false
            }
        );
        let sent: Value = serde_json::from_slice(&api.last_request().body).unwrap();
        assert_eq!(sent["model"], MODEL);
        assert_eq!(sent["messages"].as_array().unwrap().len(), 3);
    }

    #[test]
    fn rejects_unusable_prompts() {
        let huge = "x".repeat(MAX_PROMPT_BYTES + 1);
        for (messages, code) in [
            (json!([]), "invalid_request"),
            (
                json!([{ "role": "system", "content": "hi" }]),
                "invalid_request",
            ),
            (
                json!([{ "role": "assistant", "content": "hi" }]),
                "invalid_request",
            ),
            (
                json!([{ "role": "user", "content": " " }]),
                "invalid_request",
            ),
            (
                json!([{ "role": "user", "content": huge }]),
                "prompt_too_large",
            ),
        ] {
            let body = json!({ "messages": messages }).to_string();
            assert_eq!(params(body.as_bytes()).unwrap_err().code, code);
        }
    }
}
