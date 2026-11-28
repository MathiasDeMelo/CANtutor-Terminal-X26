// Started by VoiceOS with its built-in bun (see voiceos.integration.json), like VoiceOS's own plugins.
// It runs the Python voice server and connects it straight to VoiceOS (stdin/stdout).
const server = Bun.spawn(["/bin/bash", `${import.meta.dir}/start_voice_plugin.sh`], {
  stdin: "inherit",
  stdout: "inherit",
  stderr: "inherit",
});
process.exit(await server.exited);
