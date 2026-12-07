# logsummary

Quick summary of an application log: line count, time span, levels, and where the errors are.

    python3 logsummary.py app.log
    python3 logsummary.py app.log --json     # for the nightly ops mail
    python3 logsummary.py app.log --top 3

Every service on the node writes to the same file, one line per event:

    <timestamp> | <LEVEL> | <service> | <message>

`app.log` in this folder is last night's log from node 3.
