---
name: artemis-android
description: "Use Google ARTEMIS when asked to diagnose Android automation setup, check a connected test device or run authorized mobile UI tasks through MCP."
metadata:
  source: "https://github.com/google/artemis"
  commit: "351ca8422f7b5b54e80a9c1ce03a222e02415b6b"
  ref: "main"
---

# Android testing with ARTEMIS

Start in the ARTEMIS checkout with the locked environment installed. Check the CLI before starting a device task.

```bash
uv run artemis --help
uv run artemis doctor
```

Connect the MCP client to the checkout's Python environment with the repository as its working directory.

```bash
python -m mcp_server
```

Use mobile_diagnose to check availability and mobile_get_device_state to confirm the selected device. Stop if multiple targets are ambiguous. The first task can install an accessibility helper. Screenshots may reach a model provider. Confirm the intended device, data scope and provider settings before proceeding.

For a short read-only check, ask mobile_run_task to open Settings and report the battery level. Track progress with mobile_manage_task and review failures with mobile_inspect_trace. Report observed values only. Keep screenshots and traces private.
