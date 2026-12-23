/**
 * Everything that differs between the website and the Android app lives here.
 * The website talks to its own server with a cookie. The app talks to a server
 * at VITE_API_URL and carries a token instead.
 */
import { Capacitor } from "@capacitor/core";

export const API_BASE: string = import.meta.env.VITE_API_URL ?? "";
export const usesToken = API_BASE !== "";
export const isNativeApp = Capacitor.isNativePlatform();

const TOKEN_KEY = "mb_token";

export const getToken = (): string | null => localStorage.getItem(TOKEN_KEY);
export const setToken = (token: string): void => localStorage.setItem(TOKEN_KEY, token);
export const clearToken = (): void => {
  localStorage.removeItem(TOKEN_KEY);
  void scheduleMedicineAlarms([]); // logged out: the phone must stop ringing for this person
};

/**
 * Tell the phone which medicine times to ring at, every day. The website cannot
 * set alarms, so this does nothing there. Called whenever the patient's set of
 * reminder times loads or changes.
 *
 * The alarm never names a medicine: a phone's lock screen can be read by anyone nearby.
 */
export async function scheduleMedicineAlarms(times: string[]): Promise<void> {
  if (!isNativeApp) return;
  try {
    const { LocalNotifications } = await import("@capacitor/local-notifications");
    const pending = await LocalNotifications.getPending();
    if (pending.notifications.length) {
      await LocalNotifications.cancel({ notifications: pending.notifications.map((n) => ({ id: n.id })) });
    }
    const wanted = [...new Set(times)].filter((t) => /^\d{2}:\d{2}$/.test(t));
    if (!wanted.length) return;
    const allowed = await LocalNotifications.requestPermissions();
    if (allowed.display !== "granted") return;
    await LocalNotifications.schedule({
      notifications: wanted.map((t) => {
        const [hour, minute] = t.split(":").map(Number);
        return {
          id: hour * 100 + minute + 1, // one alarm for each time of day
          title: "Medicine time",
          body: "Open MediBridge to see what to take now.",
          schedule: { on: { hour, minute }, allowWhileIdle: true },
        };
      }),
    });
  } catch {
    // Alarms are a help, not a need: the list on the Daily screen still works without them.
  }
}
