use lambda_http::Error;

#[tokio::main]
async fn main() -> Result<(), Error> {
    frontier_arcana_claude::serve().await
}
