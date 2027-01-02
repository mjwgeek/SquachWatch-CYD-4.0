# CYD40 upstream sync: review required

Blocked input: 4bef0810504437c9ffed7bfdc90c1a7c85bb5429 / 851ca49bf2b00d3359fa7f13275e304a9b62f942

Reason: Source merge conflicts

Production master, signed OTA firmware and Pages were not changed.
Resolve the listed paths in a staging branch, build both variants, verify OTA layout and review before merging.

Affected paths:
~~~
README.md
extra_script.py
include/batt_log.h
src/main.cpp
src/ota_wifi.cpp
src/ui_settings.cpp
web-flasher/index.html
~~~

Conflict report: https://github.com/mjwgeek/SquachWatch-CYD-4.0/actions/runs/53258371920
The schedule retries when either input changes. Manual dispatch retries immediately.
