import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  pi.on("session_start", async () => {
    const active = pi.getActiveTools();
    const desired = [...new Set([...active, "grep", "find", "ls"])];
    pi.setActiveTools(desired);
  });
}
