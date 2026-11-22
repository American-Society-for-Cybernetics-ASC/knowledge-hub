# Supabase
Create a project at [supabase.com](https://supabase.com)

# Vercel
Create a project at [vercel.com](https://vercel.com).

# Google Cloud Project
1. Create a google cloud project, within your Google Workspace organisation.
2. Create a service account using https://console.cloud.google.com/iam-admin/serviceaccounts.
3. For the servive account, navigate to `manage permissions` -> `manage access` and grant the service account the `Service Usage Consumer` role via Google Cloud Console's IAM
4. Per https://knowledge.workspace.google.com/admin/users/assign-specific-admin-roles#service-account, grant a service account "Groups Editor" role via the google workspaces interface (**Not the cloud console**)
5. Follow https://vercel.com/docs/oidc/gcp to configure Google OIDC, which grants the server access to the service account
6. Enable the Gmail API at https://console.developers.google.com/apis/api/gmail.googleapis.com/overview
6. Enable the Cloud Identity API at https://console.cloud.google.com/apis/api/cloudidentity.googleapis.com/overview.

## Google OAuth
Go to https://console.developers.google.com/auth/overview and configure OAuth.

Set the audience to "internal", so that we can serve members of our organization without getting Google' approval.


Create an OAuth Client at https://console.cloud.google.com/auth/clients.
- Authorized JavaScript origins: `https://asc-cybernetics-hub.vercel.app`.
- Authorized redirect URIs: `https://asc-cybernetics-hub.vercel.app/api/oauth/google_callback`.
Make sure you copy down the values of GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET when you create this client!

# Environment Variables
In your vercel project, navigate to `/settings/environments/production`. Ensure you have the following environment variables set:

## DATABASE_URL
1. Go [here](https://supabase.com/dashboard/project/_?showConnect=true&method=transaction).
2. Select Direct (Connection string), Method=Transaction Pooler and type=URI
3. Copy the **Session Pooler** connection string (not the direct connection — 
   the direct connection requires IPv6 and often fails, especially on Windows)
    - Replace [YOUR-PASSWORD] with the database password. If you do not know the database password, you will have to reset it.
4. Add a **secret** environment variable `DATABASE_URL` set to that connection string.

See Supabase's [connection docs](https://supabase.com/docs/guides/database/connecting-to-postgres) for more detail.

## SECRET_KEY and FERNET_KEY
See [here](https://pip.pypa.io/en/stable/installation/) for how to install pip.

If you have pip installed, run the following to generate a pair of keys
```bash
pip install uv
uv run generate_keys.py
```

Add **secret** environment variables SECRET_KEY and FERNET_KEY appropriately.
- SECRET_KEY does not include the "-----BEGIN RSA PRIVATE KEY-----" or "-----END RSA PRIVATE KEY-----" sections.

## BACKEND_ROOT_PATH and NEXT_PUBLIC_API_URL
Add a **config** variable NEXT_PUBLIC_API_URL, with its value set to `/api`.

Add a **config** variable BACKEND_ROOT_PATH, with its value *also* set to `/api`.
- These being separate variables is necessary for local delpoyment to work.

## FRONTEND_DOMAIN
Add a **config** variable FRONTEND_DOMAIN, with its values set to `https://<YOUR-DOMAIN>`.

## BACKEND_DOMAIN
Add a **config** variable BACKEND_DOMAIN, with its values set to `https://<YOUR-DOMAIN>/api`.


## GOOGLE_WORKLOAD_IDENTITY_POOL and GOOGLE_WORKLOAD_IDENTITY_PROVIDER
Add **config** variable GOOGLE_WORKLOAD_IDENTITY_POOL set to `vercel`.
Add **config** variable GOOGLE_WORKLOAD_IDENTITY_PROVIDER *also* set to `vercel`.

## GOOGLE_CLOUD_PROJECT_NUMBER and SERVICE_ACCOUNT_EMAIL
Add a **config** variable GOOGLE_CLOUD_PROJECT_NUMBER set to your google cloud project number (visible from the cloud dashboard).

Add a **config** variable SERVICE_ACCOUNT_EMAIL set to the email of the service account configured in your Google Cloud project.

## GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET
Add **secret** variables GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET with the values you saved while setting up Google OAuth.

# Production Deploy
Login with
```bash
vercel login
```

Deploy with the .following. **BE CAREFUL** as this will run database migrations which may be hard to revert.
```bash
vercel deploy --prod --archive=tgz
```

# Troubleshooting
## Preview Deployments
Ideally, you could preview a deployment with:
```bash
vercel deploy --archive=tgz
```

This requires going through the entire setup process again, including a new supabase project to test out database migrations. A number of features, including google workspaces integrations, will cause issues on a preview deployment.

## Vercel Services are in beta
This feature simplifies our deployment massively, and solves a domain issue very neatly. However, if the feature breaks, the same setup can be recreated with a [proxy project](https://vercel.com/kb/guide/how-can-i-serve-multiple-projects-under-a-single-domain#with-a-proxy-project).

## Deployed from wrong folder
If you ran `vercel deploy` from anywhere other than the root folder, you may have deployed one of the projects without the other.

This would look like the following symptoms:
- A successful deployment
- One of the services is innacessible
- On the deployment inspection page there is no "Services Graph"

To fix this:
- Check Vercel's Settings -> Build and Deployment -> Root Directory, and make sure it is unset.
- redeploy from the root folder. Make sure that `Running "npm run build"` and `Using Python` show up in the build logs.