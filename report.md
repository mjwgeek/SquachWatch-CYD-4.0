# CYD40 upstream sync: review required

Blocked input: 4bef0810504437c9ffed7bfdc90c1a7c85bb5429 / 40214a7c5f4a720bfd57767ef950e66a066b2d9b

Reason: Source merge conflicts

Production master, signed OTA firmware and Pages were not changed.
Resolve the listed paths in a staging branch, build both variants, verify OTA layout and review before merging.

Affected paths:
~~~
README.md
src/main.cpp
web-flasher/index.html
~~~

Conflict report: https://github.com/mjwgeek/SquachWatch-CYD-4.0/actions/runs/52601569607
The schedule retries when either input changes. Manual dispatch retries immediately.
