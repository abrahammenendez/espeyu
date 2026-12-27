<!--
  SPDX-FileCopyrightText: 2026 Abraham Menéndez
  SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Releasing

Espeyu ships through Google Play only, and merging a pull request to `main` is
the release. Everything past the internal track is a deliberate step.

## On merge

The `Release` workflow runs `Verify`, then semantic-release, then the publish
job. semantic-release reads the squash-merged pull request titles, works out the
version, tags it, and publishes the GitHub release. The publish job signs the
bundle with the upload key and runs `publishReleaseApps`, which uploads the
bundle and the store listing to the internal track.

`feat` makes a minor release and `fix`, `revert`, and `chore` a patch, so every
merge reaches the internal track. Nobody but the internal testers sees it until
someone promotes it.

## Promoting a build

Run the `Promote` workflow from the Actions tab and choose `alpha`, the closed
test, or `production`. It builds nothing: Play moves a bundle it already has, one
track at a time. `alpha` takes the newest build on internal, and `production`
takes the newest on alpha, which is what the testers ran.

## Release notes and store listing

[`release-notes/en-US/default.txt`](../app/src/main/play/release-notes/en-US/default.txt)
is what Play shows for the next upload, up to 500 characters. Update it in the
pull request that changes something a user would notice.

[`listings/en-US/`](../app/src/main/play/listings/en-US) holds the title, the
descriptions, and the graphics, and every release publishes them, so an edit made
in the Play Console is overwritten by the next merge. Play takes an icon of
512x512, a feature graphic of 1024x500, and screenshots between 320 and 3840 px
a side whose long side is at most twice the short one.

English is the default language, so it is the listing anyone without a
translation sees. `listings/es-ES/` and `listings/es-419/` hold the Spanish text
for Spain and Latin America, which differ only in a few words, and the same phone
screenshots with Spanish titles. `ar`, `de-DE`, `fr-FR`, `hi-IN`, `id`, `it-IT`,
`ja-JP`, `ko-KR`, `pl-PL`, `pt-BR`, `ru-RU`, `th`, `tr-TR`, `vi`, and `zh-TW` hold
Arabic, German, French, Hindi, Indonesian, Italian, Japanese, Korean, Polish,
Brazilian Portuguese, Russian, Thai, Turkish, Vietnamese, and Traditional Chinese
the same way. The app's Traditional Chinese sits in `values-b+zh+Hant`, so phones
set to Hong Kong or Macau Chinese get it too, while only Taiwan has a listing. None
has its own icon or feature graphic, so Play shows the English ones. Play
documents no fallback from one Spanish listing to the other, so a change to one
goes into both. Release notes stay English only.

Three scripts make the graphics, and each lists its Python packages
at the top, so `uv run` installs them. Arabic, Hindi, and Thai captions also need
FriBiDi (`brew install fribidi`) for Pillow to join and order their letters.
[`caption_screenshots.py`](../scripts/caption_screenshots.py) holds the
captions of screenshots 1 to 4 and composes them from the portrait and controls
in `scripts/assets/play-screenshots/`, including English. The portrait is by
[Anna Alexes on Pexels](https://www.pexels.com/photo/female-touching-long-hair-while-standing-in-room-7682976/),
used under the [Pexels licence](../LICENSES/LicenseRef-Pexels.txt). The brightness,
ring light, and zoom comparisons are illustrations of the features.
[`capture_screenshots.py`](../scripts/capture_screenshots.py) takes screenshot
5, the camera prompt, from an emulator with the debug build installed, in every
listing's language, English included. With `--walkthrough DIR` it also saves
the denied prompt and the about dialog with the text on each, which is how a
translation gets checked on a real screen.
[`draw_play_graphics.py`](../scripts/draw_play_graphics.py) draws the icon and the
feature graphic, with the mark that `ic_mark.xml` draws and the app's fonts.

```sh
uv run scripts/draw_play_graphics.py
uv run scripts/caption_screenshots.py de-DE  # or no locale, for all of them
./gradlew installDebug
uv run scripts/capture_screenshots.py --walkthrough /tmp/espeyu-walkthrough
```

The default language and the contact details sit together in `play/`, because
Play replaces them as one: a detail missing from the repository is blanked.

## One-time setup

### The robot account

Either route below ends with the two values the workflows need: the provider's
resource name and the account's email address.

#### With gcloud

Google Cloud Shell, once:

```sh
PROJECT_ID=espeyu  # project ids are global, so take another if this one is gone
REPO=abrahammenendez/espeyu

gcloud projects create "$PROJECT_ID"
gcloud config set project "$PROJECT_ID"
gcloud services enable androidpublisher.googleapis.com iamcredentials.googleapis.com

gcloud iam service-accounts create espeyu-release --display-name="Espeyu release"

gcloud iam workload-identity-pools create espeyu-github-pool \
  --location=global --display-name="GitHub Actions"

# The condition is what stops another repository minting tokens for this account.
gcloud iam workload-identity-pools providers create-oidc espeyu-github-provider \
  --location=global \
  --workload-identity-pool=espeyu-github-pool \
  --issuer-uri="https://token.actions.githubusercontent.com" \
  --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository" \
  --attribute-condition="assertion.repository == '$REPO'"

PROJECT_NUMBER=$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')

gcloud iam service-accounts add-iam-policy-binding \
  "espeyu-release@$PROJECT_ID.iam.gserviceaccount.com" \
  --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/espeyu-github-pool/attribute.repository/$REPO"

echo "projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/espeyu-github-pool/providers/espeyu-github-provider"
```

#### In the Cloud Console

1. Create a project, and take its number from the Project info card on the
   dashboard.
2. APIs and Services, Library: enable the Google Play Android Developer API and
   the IAM Service Account Credentials API.
3. IAM and Admin, Service Accounts: create one called `espeyu-release`. Its email
   address is the second value the workflows need.
4. IAM and Admin, Workload Identity Federation, New workload provider and pool:
   call the pool `espeyu-github-pool`, pick OpenID Connect (OIDC), give the
   provider the ID `espeyu-github-provider`, the issuer URL
   `https://token.actions.githubusercontent.com` and the default audience.
5. On the same provider, map `google.subject` to `assertion.sub` and
   `attribute.repository` to `assertion.repository`, then add the condition
   `assertion.repository == 'abrahammenendez/espeyu'`.
6. On the pool's own page, grant access to `espeyu-release` through service
   account impersonation, with attribute name `repository` and attribute value
   `abrahammenendez/espeyu`. That value field takes the repository alone: the
   console prefixes the pool path itself, and pasting a whole `principalSet://`
   string there yields a binding for a repository by that name, which matches no
   token and fails later as "Error requesting access token". Afterwards the
   console offers a config file for a workload that reads its token from a path on
   disk. Dismiss it: the workflow asks GitHub for a fresh token and writes its own.

`PROJECT_NUMBER` is on the dashboard's Project info card, and is not the service
account's own id. The provider's resource name, the first value the workflows
need, is
`projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/espeyu-github-pool/providers/espeyu-github-provider`,
or read it back rather than assembling it:

```sh
gcloud iam workload-identity-pools providers describe espeyu-github-provider \
  --location=global --workload-identity-pool=espeyu-github-pool --format='value(name)'
```

Either route, read the grant back before moving on. One member, ending in
`/attribute.repository/abrahammenendez/espeyu`, holding
`roles/iam.workloadIdentityUser`:

```sh
gcloud iam service-accounts get-iam-policy espeyu-release@espeyu.iam.gserviceaccount.com
```

GitHub trades its own token for a short-lived one belonging to that account, so
no key file exists to leak or rotate. The account itself holds no project roles:
the only binding is the one that lets this repository impersonate it, and what it
may do to the app comes from the Play Console invite below.

### Play Console

Users and permissions, Invite new user, the service account's email address.
For Espeyu, grant it "Release apps to testing tracks", "Release to production,
exclude devices, and use Play App Signing" and "Manage store presence". The
permissions dialog has its own Apply button and the page below it a second one,
and applying without saving leaves the account able to stage an upload but not to
commit it, which Play reports as a bare 403 on the edit.

### GitHub

Settings, Environments, an environment named `prod` with a deployment branch rule
for `main`. It holds two secrets and two variables:

```sh
base64 < ~/keystores/espeyu-upload.jks | gh secret set GOOGLE_UPLOAD_KEYSTORE --env prod
gh secret set GOOGLE_UPLOAD_KEYSTORE_PASSWORD --env prod
gh variable set GOOGLE_WORKLOAD_IDENTITY_PROVIDER --env prod  # the line the block above printed
gh variable set GOOGLE_SERVICE_ACCOUNT --env prod             # espeyu-release@espeyu.iam.gserviceaccount.com
```

### The first upload

The Play API cannot create an app's first release, so the first bundle went up
by hand through the Console. Nothing since has.
