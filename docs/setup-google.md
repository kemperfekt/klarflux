# Google setup

One-time setup that lets the daily run read job alerts without access to the mailbox (ADR-0017). It takes about 30 minutes in a desktop browser. Nothing from this setup goes into the repository: identifiers are stored as GitHub secrets or script properties.

Result:

- An Apps Script in the candidate's Google account copies new alert messages into the *alert buffer* folder every hour and deletes buffer files after three days.
- A service account without keys can see only the alert buffer; GitHub Actions of this repository may act as it via Workload Identity Federation.

Before you start:

- **Use one Google account throughout:** the account whose Gmail receives the job alerts. Check the account shown in the top right of every console (Google Cloud, Apps Script, Drive) before you create anything; the script reads the mailbox of the account it is created in.
- **On a phone or tablet,** paste into the Apps Script editor with a long tap → *Paste*.

## 1. Create a Google Cloud project

1. Open the [Google Cloud console](https://console.cloud.google.com/) and create a project named `klarflux`.
2. Note the **project number** from the project dashboard.

## 2. Enable the APIs

In *APIs & Services → Library*, enable:

- IAM Service Account Credentials API
- Security Token Service API
- Google Drive API

## 3. Create the service account

1. *IAM & Admin → Service Accounts → Create service account*, name `klarflux-run`.
2. Grant **no roles** and create **no keys**.
3. Note the service account's **e-mail address**.

## 4. Create the workload identity pool

1. *IAM & Admin → Workload Identity Federation → Create pool*, name `github`.
2. Add a provider of type **OpenID Connect (OIDC)**, name `klarflux`, issuer `https://token.actions.githubusercontent.com`.
3. Attribute mapping:
   - `google.subject` = `assertion.sub`
   - `attribute.repository` = `assertion.repository`
4. Attribute condition: `assertion.repository == 'kemperfekt/klarflux'`

The condition ensures that only workflows of this repository can use the pool.

## 5. Allow the repository to act as the service account

1. Open the service account from step 3 → *Permissions* → *Grant access*.
2. Principal (replace `PROJECT_NUMBER`):

   ```
   principalSet://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/github/attribute.repository/kemperfekt/klarflux
   ```

3. Role: **Workload Identity User**.

## 6. Install the export script

1. Open [Apps Script](https://script.google.com/) and create a project named `Klarflux alert export`.
2. *Project settings*: enable **Show "appsscript.json" manifest file in editor**.
3. In the editor, replace the content of `appsscript.json` with [`apps-script/src/appsscript.json`](../apps-script/src/appsscript.json).
4. Rename `Code.gs` to `main.gs` and paste [`apps-script/src/main.js`](../apps-script/src/main.js). Add a file `logic.gs` and paste [`apps-script/src/logic.js`](../apps-script/src/logic.js).
5. *Project settings → Script properties*: add `LABEL` with the exact name of the Gmail label that receives job alerts.
6. In the editor, select the function `setup` and click **Run**. Google asks for permission: read Gmail, manage files the script creates, and run on a schedule. The app is your own and unverified; continue via *Advanced*.
7. *Executions* shows a line `alerts.export listed=… exported=… deleted=…`.

`setup` creates the folder *Klarflux alert buffer* in your Drive and an hourly trigger. Messages are only read; labels and read status stay unchanged.

Alternatively, the script can be deployed from a computer with [`clasp`](https://github.com/google/clasp).

## 7. Share the alert buffer with the service account

1. In Google Drive, open the folder *Klarflux alert buffer* → *Share*.
2. Add the service account's e-mail address as **Viewer**; do not notify. Drive does not suggest service accounts: type the full address and confirm it with the Enter key.
3. Note the **folder ID**: the part of the folder's URL between `/folders/` and any `?`, without spaces.

## 8. Store the identifiers as GitHub secrets

In the repository: *Settings → Secrets and variables → Actions → New repository secret*:

| Secret | Value |
| --- | --- |
| `KLARFLUX_WIF_PROVIDER` | `projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/github/providers/klarflux` |
| `KLARFLUX_SERVICE_ACCOUNT` | The service account's e-mail address |
| `KLARFLUX_BUFFER_FOLDER_ID` | The folder ID from step 7 |

## 9. Check access

*Actions → Google access check → Run workflow*. The log shows `google.access buffer_files=N`; N equals the number of files in the alert buffer. If the job fails with HTTP 404, the folder ID secret does not match the folder or the folder is not shared with the service account.

## 10. Create the Klarflux sheet

1. In the *APIs & Services → Library* of the `klarflux` project, enable the **Google Sheets API**.
2. In Google Drive, create a folder `Klarflux` and move the alert buffer into it. If the folder sits inside a shared folder, open *Share → Settings* and turn on **Limit access**: otherwise it inherits the parent's sharing, for example "anyone with the link". Check that only you and the service account have access.
3. In the `Klarflux` folder, create an empty Google Sheet, for example `Klarflux Daten`.
4. Share it with the service account's e-mail address as **Editor**; do not notify.
5. Store its ID as the GitHub secret `KLARFLUX_SHEET_ID`: the part of the sheet's URL between `/d/` and `/edit`.
6. *Actions → Retrieve postings → Run workflow*. The first run creates the tabs and header rows of the [sheet contract](sheet-contract.md) and protects the tabs Klarflux writes.

## What the script can and cannot do

The script's permissions are limited by its scopes, not only by its code: `gmail.readonly` allows reading mail but not deleting, moving, labelling or marking it as read; `drive.file` allows access only to files the script created itself. Alert messages therefore stay unchanged in the mailbox; only the copies in the alert buffer are deleted after three days.

## Updating the script

When files in `apps-script/src/` change, paste them into the editor again (or run `clasp push`).
