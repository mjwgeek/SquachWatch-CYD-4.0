# CYD40 upstream sync: review required

Blocked input: f4bfdfda7ded60a4e1fb4ccf20a42fa4ba062fa1 / 2dc2212330495f5c269a04780b3d62f82e415fff

Reason: Source merge conflicts

Production master, signed OTA firmware and Pages were not changed.
Resolve the listed paths in a staging branch, build both variants, verify OTA layout and review before merging.

Affected paths:
~~~
README.md
src/main.cpp
src/ota_wifi.cpp
src/type_icons_art.h
~~~

Conflict report: https://github.com/mjwgeek/SquachWatch-CYD-4.0/actions/runs/50140956177
The schedule retries when either input changes. Manual dispatch retries immediately.
