# Google Drive Setup for LIFEflow AI

To enable Google Drive encrypted backup and storage in LIFEflow AI, you need to configure an OAuth Client in the Google Cloud Console.

## 1. Create a Google Cloud Project
1. Go to the [Google Cloud Console](https://console.cloud.google.com/).
2. Create a new project named "LIFEflow AI Storage".

## 2. Enable Google Drive API
1. In the sidebar, navigate to **APIs & Services** > **Library**.
2. Search for **Google Drive API**.
3. Click **Enable**.

## 3. Configure OAuth Consent Screen
1. Go to **APIs & Services** > **OAuth consent screen**.
2. Choose **External** (or Internal if you have a Google Workspace) and click Create.
3. Fill in the required fields (App name: "LIFEflow AI").
4. Add the scope `https://www.googleapis.com/auth/drive.file`. This narrow scope ensures LIFEflow can only access files and folders it creates itself.
5. Add your own email as a Test User.

## 4. Create OAuth Client ID
1. Go to **APIs & Services** > **Credentials**.
2. Click **Create Credentials** > **OAuth client ID**.
3. Choose **Web application**.
4. Set the name to "LIFEflow Local Setup".
5. Add an Authorized redirect URI: `http://localhost:8000/api/storage/google/callback`.
6. Click **Create**.

## 5. Configure LIFEflow
1. Copy the **Client ID** and **Client Secret**.
2. Open the `.env` file in the root of your LIFEflow repository.
3. Set the variables:
   ```env
   GOOGLE_CLIENT_ID=your_client_id_here
   GOOGLE_CLIENT_SECRET=your_client_secret_here
   ```
4. Generate a random 32-byte encryption key for local encryption:
   ```bash
   openssl rand -base64 32
   ```
   Add it to your `.env`:
   ```env
   ENCRYPTION_MASTER_KEY=your_generated_key_here
   ```

## 6. Restart LIFEflow
Run the one-click launcher to restart the backend with the new configuration:
```powershell
.\run.ps1
```

## 7. Connect in the App
1. Open LIFEflow (http://localhost:3000).
2. Go to **Settings** > **Storage**.
3. Click **Connect Google Drive** and complete the OAuth flow.
