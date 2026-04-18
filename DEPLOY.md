# Deploy MCP1 to Fly.io

End-to-end, ~20 minutes. Assumes you've never used Fly before.

## 1. Push to GitHub

In the project folder:

```bash
git init
git add .
git commit -m "Initial MCP1"
gh repo create MCP1 --public --source=. --push
```

(Or do this through the GitHub web UI — make sure `.gitignore` is in there so secrets can't leak.)

## 2. Install the Fly CLI

```bash
# macOS
brew install flyctl

# Linux / WSL
curl -L https://fly.io/install.sh | sh

# Windows (PowerShell)
iwr https://fly.io/install.ps1 -useb | iex
```

Then sign up / log in:

```bash
fly auth signup    # first time
fly auth login     # later
```

Fly will ask for a credit card during signup. The free tier covers what we need (~3 small VMs), but they require a card on file.

## 3. Generate your API key

This is the secret that protects your server. Generate a random one:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

Copy the output. You'll use it twice — once when setting it as a Fly secret, once when registering the connector in Claude.ai. **Don't put it in any file.**

## 4. Launch the app

From the project folder:

```bash
fly launch --no-deploy
```

This reads `fly.toml`, asks a couple of questions:

- **App name**: hit enter to use `mcp1`. If it says "taken globally", pick `mcp1-yourname` or similar.
- **Region**: pick the one closest to you (e.g., `iad` US-east, `lhr` London, `fra` Frankfurt).
- **Postgres / Redis / Sentry**: say no to all.

This creates the app on Fly but doesn't deploy yet — we need the secret first.

## 5. Set the API key as a secret

```bash
fly secrets set MCP_API_KEY=<paste-the-key-from-step-3>
```

This stores the key on Fly's side. It's never in your repo or your Docker image.

## 6. Deploy

```bash
fly deploy
```

Takes 2–5 minutes the first time. When it's done, Fly prints your URL — something like `https://mcp1.fly.dev`.

## 7. Sanity check

```bash
# Health check (no auth)
curl https://mcp1.fly.dev/health
# → {"status":"ok"}

# MCP endpoint without auth — should fail
curl https://mcp1.fly.dev/mcp
# → {"error":"unauthorized"}

# With auth — should respond (will return MCP protocol JSON)
curl -H "X-API-Key: <your-key>" https://mcp1.fly.dev/mcp
```

If those three work, the server is live and protected.

## 8. Register in Claude.ai

1. Settings → Connectors → **Add custom connector**
2. **Name**: MCP1 (or "Doggi Coaching")
3. **URL**: `https://mcp1.fly.dev/mcp`
4. **Advanced**: add a custom header
   - Name: `X-API-Key`
   - Value: your key from step 3
5. Save.

In any chat: click the **+** in the input → Connectors → toggle MCP1 on. Claude can now call your 7 tools.

---

## Common stuff

**Push code updates**: `git push` then `fly deploy`. That's it.

**See logs**: `fly logs` (live tail) or `fly logs -i <instance>`.

**Rotate the API key**: generate a new one, `fly secrets set MCP_API_KEY=<new>`, then update the header in Claude.ai. Old key dies on the next deploy.

**Server seems slow on first request**: free-tier machines auto-stop after idle. First call wakes them up (~5–15s). Set `min_machines_running = 1` in `fly.toml` to keep one always-on (~$2/mo).

**Edit lessons or data**: change the markdown/JSON files, commit, `fly deploy`. No code change needed.
