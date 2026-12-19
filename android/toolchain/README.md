# Lua toolchain extension

This package is the separate Android Lua toolchain extension for QFLI Studio.
Its package identity is `com.azurekiln.qfli.script.toolchain`.

The current source selects candidate Lua source/bytecode run and nonexecuting
source-to-bytecode compile actions. It does not establish installed runtime
availability. No CLI alias or nested PATH capability is advertised. The OHOS
profile remains unavailable until its actual receiver is integrated.

The selected capability document describes only Lua `run` and `compile`.
Neither action accepts `queryModes`. It preserves valid Unicode without
normalization and uses one canonical byte representation for capability identity.

[Developer documentation](docs/development.md)
