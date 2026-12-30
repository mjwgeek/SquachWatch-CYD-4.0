# CYD40 upstream sync: review required

Blocked input: 4bef0810504437c9ffed7bfdc90c1a7c85bb5429 / ef2d1b4a415c5e048df3308babbe81e585435a7f

Reason: Source merge conflicts

Production master, signed OTA firmware and Pages were not changed.
Resolve the listed paths in a staging branch, build both variants, verify OTA layout and review before merging.

Affected paths:
~~~
README.md
include/batt_log.h
src/main.cpp
src/ui_settings.cpp
web-flasher/index.html
~~~

Conflict report: https://github.com/mjwgeek/SquachWatch-CYD-4.0/actions/runs/52823903422
The schedule retries when either input changes. Manual dispatch retries immediately.
