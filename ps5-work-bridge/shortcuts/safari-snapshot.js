/*
 * PS5 Work Bridge — Safari "Run JavaScript on Web Page" Shortcut action.
 *
 * Launch this action from the Share Sheet while viewing the already-signed-in
 * AniketosHEN local dashboard (port 5055) on the SAME Wi-Fi as your PS5.
 * Returns only sanitized telemetry as a JSON STRING for your next Shortcuts
 * "Get Contents of URL" action. No upload, control or credentials in this JS.
 *
 * NEVER paste your PS5 PIN or Cloudflare upload token into this file.
 */
(async function () {
  try {
    const host = location.hostname;
    const privateHost =
      /^(?:192\.168\.|10\.|172\.(?:1[6-9]|2[0-9]|3[01])\.)/.test(host) ||
      host === "localhost" || host.endsWith(".local");
    if (location.protocol !== "http:" || location.port !== "5055" || !privateHost) {
      throw new Error("Open the local AniketosHEN site at port 5055 in Safari.");
    }
    const response = await fetch("/api/v1/console", {
      credentials: "same-origin",
      cache: "no-store"
    });
    if (!response.ok) {
      throw new Error("AniketosHEN returned HTTP " + response.status + ". Sign in to its dashboard.");
    }
    const result = await response.json();
    if (!result || !result.data || !result.data.live) {
      throw new Error("No console telemetry in AniketosHEN API response.");
    }
    const consoleData = result.data;
    const telemetry = consoleData.live;
    const services = consoleData.services || {};
    const numeric = (value, min, max) =>
      typeof value === "number" && isFinite(value) && value >= min && value <= max
        ? value : null;
    const allowlisted = {
      schema: 1,
      firmware: String(consoleData.firmware || "unknown").slice(0, 32),
      hen_version: String(consoleData.hen_version || "unknown").slice(0, 32),
      services: {
        daemon: services.daemon === true,
        toolbox: services.toolbox === true,
        kstuff: services.kstuff === true
      },
      live: {
        cpu_temperature_c: numeric(telemetry.cpu_temperature_c, -20, 125),
        soc_temperature_c: numeric(telemetry.soc_temperature_c, -20, 125),
        fan_percent: numeric(telemetry.fan_percent, 0, 100),
        memory_total_mb: numeric(telemetry.memory_total_mb, 0, 100000),
        memory_used_mb: numeric(telemetry.memory_used_mb, 0, 100000),
        storage_free_bytes: numeric(telemetry.storage_free_bytes, 0, 1e15),
        shell_fps: numeric(telemetry.shell_fps, 0, 500),
        uptime_seconds: numeric(telemetry.uptime_seconds, 0, 1e10)
      }
    };
    // JSON string for a Shortcuts Text/Files request body; no identity fields.
    completion(JSON.stringify(allowlisted));
  } catch (error) {
    // Explicit failure object; Worker rejects it and will not overwrite data.
    completion(JSON.stringify({
      error: "PS5_SNAPSHOT_UNAVAILABLE",
      detail: String(error && error.message || error).slice(0, 150)
    }));
  }
})();