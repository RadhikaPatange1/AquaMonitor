import { AquaMonitorShell } from "@/components/AquaMonitorShell";

export default function HomePage() {
  const appName = process.env.NEXT_PUBLIC_APP_NAME ?? "AquaMonitor";
  return <AquaMonitorShell appName={appName} />;
}
