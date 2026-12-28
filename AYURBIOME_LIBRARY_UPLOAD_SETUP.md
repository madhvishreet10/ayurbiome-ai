# AyurBiome Private Library Upload Portal — Setup

This guide enables the authenticated administrator portal at:

`https://ayurbiome-ai.netlify.app/library-admin.html`

The portal code is deployed with the Netlify `public/` directory. It uploads PDF bytes directly to a private S3-compatible bucket using a short-lived signed URL. The Render API never serves the PDF publicly.

## Current implementation boundary

The portal supports authenticated PDF upload, SHA-256 duplicate detection, byte-level checksum verification, and a PostgreSQL upload inventory. It does **not yet** run OCR, chapter/verse extraction, or search indexing. Those are the next pipeline stage.

## Required services

1. A persistent PostgreSQL database reachable from the Render API.
2. A private S3-compatible object-storage bucket (Cloudflare R2 is supported).
3. Render environment variables listed below.

Do not use the existing Render Free web-service filesystem for PDFs: it is ephemeral. A Render Free Postgres database is also unsuitable as the permanent research catalogue if it has an expiry window. Choose a persistent database plan/provider before storing the only copy of important documents.

## Cloudflare R2 setup

1. In Cloudflare Dashboard, open **R2 Object Storage** and create a bucket, e.g. `ayurbiome-private-library`.
2. Keep the bucket private; do not enable public access or a public custom domain.
3. Create an R2 API token scoped to this bucket with **Object Read & Write** only.
4. Copy the Access Key ID and Secret Access Key once; store them only in Render Environment, never in GitHub or this chat.
5. The S3 endpoint is `https://<ACCOUNT_ID>.r2.cloudflarestorage.com`.

Configure bucket CORS to allow the Netlify admin page to PUT objects:

```json
[
  {
    "AllowedOrigins": ["https://ayurbiome-ai.netlify.app"],
    "AllowedMethods": ["PUT", "HEAD"],
    "AllowedHeaders": ["*"],
    "ExposeHeaders": ["ETag"],
    "MaxAgeSeconds": 3600
  }
]
```

## Render environment variables

Open the existing service:
https://dashboard.render.com/web/srv-dcome4rrjlhs73bulo0g

Add these in **Environment** (do not paste secrets into GitHub):

| Variable | Value |
|---|---|
| `LIBRARY_ADMIN_TOKEN` | Generate a long random secret (at least 32 random bytes); keep it private |
| `LIBRARY_DATABASE_URL` | PostgreSQL connection URL; use the Render internal URL if the DB is on Render in the same region/workspace |
| `LIBRARY_S3_ENDPOINT_URL` | `https://<ACCOUNT_ID>.r2.cloudflarestorage.com` |
| `LIBRARY_S3_BUCKET` | Exact private bucket name |
| `LIBRARY_S3_ACCESS_KEY_ID` | R2 Access Key ID |
| `LIBRARY_S3_SECRET_ACCESS_KEY` | R2 Secret Access Key |
| `LIBRARY_S3_REGION` | `auto` |

Keep the existing `CORS_ORIGIN=https://ayurbiome-ai.netlify.app`. Saving environment variables triggers a deploy on the existing Render service. The upload table is created automatically on the first authenticated library request. The SQL migration in `source/backend/migrations/postgres/001_library_uploads.sql` is also supplied for review/manual setup.

## How to upload after setup

1. Open `https://ayurbiome-ai.netlify.app/library-admin.html`.
2. Enter the Render API URL: `https://ayurbiome-research-api-ynzb.onrender.com`.
3. Enter the administrator token you configured in Render Environment.
4. Tap **Connect securely**.
5. Select a PDF (maximum 100 MB), give it a title, select its document type and language.
6. Tap **Upload PDF privately**.
7. Wait for the portal to show **STORED_PRIVATE** and refresh the document list.

The API verifies the stored object size and computes SHA-256 over the actual stored bytes before marking the upload complete.

## Security and rights

- Never make the R2 bucket public.
- Never commit database URLs, R2 keys, or the admin token to GitHub.
- Do not share the admin token in ChatGPT messages.
- Upload only documents you are authorised to store. Free download does not automatically grant commercial reuse.
- The current API still has public research endpoints; this portal's upload routes are separately protected by the administrator token.

## Next engineering stage

After the first verified private upload, implement a background ingestion worker:
PDF validation → text-layer extraction → OCR for scanned pages → page/chapter locators → human review → search index. Do not expose extracted text until rights and access rules are applied.
