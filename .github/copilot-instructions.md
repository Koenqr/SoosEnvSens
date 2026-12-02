# Copilot Instructions

## Repository state

This repository is a MicroPython firmware project for a Raspberry Pi Pico 2 W. It has no top-level README, package manifest, test suite, linter configuration, or CI workflow. There are therefore no repository-defined build, test, lint, or single-test commands.

The firmware entry point is `main.py`. Run and validate it on MicroPython hardware or a MicroPython-aware environment, not as a normal CPython application.

## Architecture

- `main.py` coordinates the device:
  - creates separate I2C buses: I2C0 (SCL GPIO 17, SDA GPIO 16) for the AHT20 and I2C1 (SCL GPIO 15, SDA GPIO 14) for the SEN69C;
  - owns the on-board LED on GPIO 25;
  - polls the AHT20 every 2 seconds and keeps 30 readings;
  - polls the SEN69C every 1 second and keeps 60 readings;
  - contains independent async loops and a separate LED loop.
- `AHTx0/micropython_ahtx0-master/ahtx0.py` is a vendored AHT10/AHT20 I2C driver. `AHT20` inherits `AHT10` and exposes `temperature` and `relative_humidity`; the package is imported from `main.py` as `AHTx0`.
- `SEN69C/SEN69C.py` implements the Sensirion SEN69C protocol. It handles command/word framing, CRC-8, data-ready checks, raw signed/unsigned conversion, unavailable-value sentinels, and returns the final named measurement dictionary.
- `prometheus.py` is a dependency-free MicroPython Prometheus text client with `Counter`, `Gauge`, `Histogram`, `Registry`, and global `REGISTRY`; `http_response()` returns an HTTP/1.0 response containing the rendered metrics.

The nested `AHTx0/micropython_ahtx0-master/` directory is the vendored package, including its own README, MIT license, setup metadata, and examples. The package README and `setup.py` do not constitute the firmware build system.

## Build and validation

There is currently no build or test command. When adding or changing firmware integration, validate with a real Pico 2 W and the configured I2C buses. MicroPython should provide the runtime modules used here, including `pin`, `I2C`, `asyncio`, `machine` APIs as applicable, and `utime`.

Do not run `main.py` under CPython as a functional test: it imports hardware-facing `pin`/I2C APIs and performs device initialization.

## Repository-specific conventions

- Keep I2C wiring explicit in `main.py`: the AHT20 uses `i2c0` and the SEN69C uses `i2c1`.
- Preserve separate sensor polling intervals and bounded histories unless the measurement behavior is intentionally changed.
- The SEN69C result keys are `pm1_0`, `pm2_5`, `pm4_0`, `pm10_0`, `humidity`, `temperature`, `voc_index`, `nox_index`, `hcho`, and `co2`. Its unavailable readings are represented as `None`.
- Preserve the SEN69C CRC-8 implementation (polynomial `0x31`, initial value `0xFF`) and raw-word scale conversions:
  - particulate readings are divided by 10;
  - humidity is divided by 100;
  - temperature is divided by 200;
  - VOC/NOx and HCHO indices are divided by 10;
  - CO2 is retained as a raw converted word.
- Keep Prometheus code compatible with MicroPython. Preserve metric-name and label validation, avoid CPython-only dependencies, and use `REGISTRY.render()` or `REGISTRY.http_response()` as the text-response boundary.
- When editing `main.py`, account for the async task startup and shared state. The module currently defines all three loops but does not schedule them. State updates made from sensor loops must update the module state explicitly; values read by the LED loop must reflect that shared state.
- AHT20 initialization is already provided by the vendored constructor and `initialize()`; avoid duplicating initialization in a way that changes reset/calibration behavior.
