# Security Notes

## Secrets

- Never commit `.env` files.
- Use `.env.example` as the template and keep it non-sensitive.

## Key rotation

This workspace previously contained real-looking credentials inside `.env`. Even though `.env` is gitignored, you should treat those keys as **compromised** and rotate/revoke them:

- **Google Gemini API key**: rotate in Google AI Studio / Google Cloud console.
- **Groq API key**: rotate in Groq dashboard.
- **AWS access keys**: disable/delete the old IAM access key pair and create a new one with least privilege.
- **Hugging Face token**: rotate in HF settings.

## Logging and PII

The agent is designed to avoid logging raw OCR text and to mask identifiers in logs.\n+
However, output JSON responses and stored `data/results/*.jsonl` may include extracted PII fields (this is the point of KYC parsing). Store these outputs securely and avoid committing them to Git.

