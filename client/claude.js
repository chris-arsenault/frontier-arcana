// Gives pages on this site the `window.claude` that Claude artifacts have, so a
// page built in Claude asks Claude here with the same code:
//
//   const sample = await claude.use("sample");
//   const { text } = await sample("Write a haiku about rain");
//
// Only `sample` is available. Terraform puts FRONTIER_ARCANA_CONFIG above this line.
(() => {
  const { region, identityPoolId, apiUrl } = FRONTIER_ARCANA_CONFIG;
  const MAX_PROMPT_BYTES = 65536;

  // --- Guest credentials: temporary AWS keys that can only call the API ---

  async function cognito(action, body) {
    const response = await fetch(`https://cognito-identity.${region}.amazonaws.com/`, {
      method: "POST",
      headers: {
        "content-type": "application/x-amz-json-1.1",
        "x-amz-target": `AWSCognitoIdentityService.${action}`,
      },
      body: JSON.stringify(body),
    });
    if (!response.ok) throw new Error(`${action} failed with HTTP ${response.status}`);
    return response.json();
  }

  async function newCredentials() {
    const { IdentityId } = await cognito("GetId", { IdentityPoolId: identityPoolId });
    const { Credentials } = await cognito("GetCredentialsForIdentity", { IdentityId });
    return Credentials;
  }

  let pending = null;

  async function credentials() {
    const current = await pending?.catch(() => null);
    // Expiration is in seconds. Renew five minutes early.
    if (!current || current.Expiration * 1000 - Date.now() < 300000) pending = newCredentials();
    return pending;
  }

  // --- AWS Signature Version 4 ---

  const encoder = new TextEncoder();
  const hex = (buffer) => [...new Uint8Array(buffer)].map((b) => b.toString(16).padStart(2, "0")).join("");
  const sha256 = async (text) => hex(await crypto.subtle.digest("SHA-256", encoder.encode(text)));

  async function hmac(key, text) {
    const imported = await crypto.subtle.importKey("raw", key, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
    return crypto.subtle.sign("HMAC", imported, encoder.encode(text));
  }

  async function signedHeaders(method, url, body) {
    const { AccessKeyId, SecretKey, SessionToken } = await credentials();
    const time = new Date().toISOString().replace(/[-:]|\.\d+/g, "");
    const scope = `${time.slice(0, 8)}/${region}/lambda/aws4_request`;
    const names = "host;x-amz-date;x-amz-security-token";
    const canonical = [
      method,
      url.pathname,
      "",
      `host:${url.host}`,
      `x-amz-date:${time}`,
      `x-amz-security-token:${SessionToken}`,
      "",
      names,
      await sha256(body),
    ].join("\n");
    let key = encoder.encode(`AWS4${SecretKey}`);
    for (const part of scope.split("/")) key = await hmac(key, part);
    const signature = hex(await hmac(key, ["AWS4-HMAC-SHA256", time, scope, await sha256(canonical)].join("\n")));
    return {
      "x-amz-date": time,
      "x-amz-security-token": SessionToken,
      authorization: `AWS4-HMAC-SHA256 Credential=${AccessKeyId}/${scope}, SignedHeaders=${names}, Signature=${signature}`,
    };
  }

  const failure = (code, message) => ({ code, message });

  async function call(method, path, { body, signal } = {}) {
    const url = new URL(path, apiUrl);
    const headers = await signedHeaders(method, url, body ?? "");
    if (body) headers["content-type"] = "application/json";
    const response = await fetch(url, { method, headers, body, signal });
    const reply = await response.json();
    if (!response.ok) throw failure(reply.code ?? "upstream_error", reply.message ?? `HTTP ${response.status}`);
    return reply;
  }

  // --- claude.use("sample") ---

  function turnsFrom(input) {
    const turns = typeof input === "string" ? [{ role: "user", content: input }] : input;
    if (!Array.isArray(turns)) throw failure("invalid_request", "input must be a string or a list of turns");
    return turns.map(({ role, content }) => ({ role, content }));
  }

  async function sample(input, options = {}) {
    if (options.images) throw failure("images_unavailable", "Images are not available here");
    if (options.tools?.length) throw failure("tools_unavailable", "Tools are not available here");
    const body = JSON.stringify({ messages: turnsFrom(input) });
    const { signal, onText } = options;
    let reply;
    try {
      reply = await call("POST", "sample", { body, signal });
    } catch (error) {
      if (signal?.aborted) throw failure("cancelled", "Cancelled");
      throw error instanceof Error ? failure("upstream_error", error.message) : error;
    }
    onText?.({ text: reply.text, delta: reply.text });
    return { ...reply, modelTierApplied: "quick" };
  }

  // The whole reply as JSON, else the body of a code fence, else the text from
  // the first bracket to the last.
  function parseJson(text) {
    const fence = /```(?:json)?\s*([\s\S]*?)```/.exec(text);
    const span = /[[{][\s\S]*[\]}]/.exec(text);
    for (const candidate of [text, fence?.[1], span?.[0]]) {
      try {
        if (candidate !== undefined) return JSON.parse(candidate);
      } catch {
        // Try the next reading.
      }
    }
    throw { ...failure("invalid_json", "The reply was not JSON"), text };
  }

  sample.json = async (input, options) => {
    const turns = turnsFrom(input);
    const last = turns.at(-1);
    if (last) last.content += "\n\nReply with only the JSON value.";
    return parseJson((await sample(turns, options)).text);
  };
  sample.limits = async () => ({
    maxPromptBytes: MAX_PROMPT_BYTES,
    modelTiers: ["default", "complex", "quick"],
  });

  window.claude = { use: async (name) => (name === "sample" ? sample : null) };
  // For the landing page.
  window.frontierArcana = { apps: () => call("GET", "apps") };
})();
