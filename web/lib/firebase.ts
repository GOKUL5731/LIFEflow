import { getApp, getApps, initializeApp } from "firebase/app";
import { getAuth, GoogleAuthProvider, signInWithPopup } from "firebase/auth";

const firebaseConfig = {
  apiKey: process.env.NEXT_PUBLIC_FIREBASE_API_KEY,
  authDomain: process.env.NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN,
  projectId: process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID,
  storageBucket: process.env.NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET,
  messagingSenderId: process.env.NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID,
  appId: process.env.NEXT_PUBLIC_FIREBASE_APP_ID,
};

export async function getFirebaseAuth() {
  if (getApps().length) return getAuth(getApp());
  let config = firebaseConfig;
  if (!Object.values(config).some(Boolean)) {
    // Firebase Hosting serves the current site's public configuration.
    const response = await fetch("/__/firebase/init.json", { redirect: "error" });
    if (!response.ok) throw new Error("Configure the Firebase web app in web/.env.local or use Firebase Hosting.");
    config = await response.json();
    if (config.projectId !== "lifeflow-ai-20260906") throw new Error("Unexpected Firebase Hosting project.");
  }
  if (!config.apiKey || !config.authDomain || !config.projectId || !config.appId) {
    throw new Error("Incomplete Firebase web app configuration. Check web/.env.local.");
  }
  return getAuth(getApps().length ? getApp() : initializeApp(config));
}

export function googleDriveProvider() {
  const provider = new GoogleAuthProvider();
  provider.addScope("https://www.googleapis.com/auth/drive.readonly");
  provider.addScope("https://www.googleapis.com/auth/drive.file");
  provider.setCustomParameters({ prompt: "consent" });
  return provider;
}

export async function signInWithGoogleDrive() {
  const result = await signInWithPopup(await getFirebaseAuth(), googleDriveProvider());
  const credential = GoogleAuthProvider.credentialFromResult(result);
  if (!credential?.accessToken) throw new Error("Google Drive permission was not granted.");
  return { user: result.user, accessToken: credential.accessToken };
}
