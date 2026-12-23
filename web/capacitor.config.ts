import type { CapacitorConfig } from "@capacitor/cli";

// The server the app talks to. A phone emulator reaches your computer at 10.0.2.2.
const api = process.env.VITE_API_URL ?? "http://10.0.2.2:8000";
const plainHttp = api.startsWith("http://"); // fine for a test on your own computer, never for real patients

const config: CapacitorConfig = {
  appId: "ai.medibridge.app",
  appName: "MediBridge",
  webDir: "dist",
  // An https page may not call an http server, so a test build is itself served over http.
  server: plainHttp ? { androidScheme: "http", cleartext: true } : { androidScheme: "https" },
  plugins: { LocalNotifications: { iconColor: "#0e5a63" } },
};

export default config;
